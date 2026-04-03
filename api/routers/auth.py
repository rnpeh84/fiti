"""
[용도]
인증 관련 REST API (회원가입, 로그인, 갱신, 로그아웃) 라우터.

[기능]
- 비밀번호는 bcrypt로 강력 해싱하여 저장 (보안 원칙).
- Redis 기반 Refresh Token 블랙리스트를 통한 로그아웃 기능 지원.
- 예외 상황(중복 아이디, 잘못된 비밀번호 등)의 확실한 HTTP 상태 코드 및 예외 처리.
- 🚨 6차 지적사항 해결: 이메일 대신 아이디(username) 기반 가입/로그인으로 전환.
"""

import time
import logging
from fastapi import APIRouter, Depends, HTTPException, Request
from passlib.context import CryptContext
from datetime import datetime, timezone

from api.schemas.auth import RegisterRequest, LoginRequest, TokenResponse, UserResponse
from api.dependencies import get_db, get_redis
from api.db.repositories import UserRepository
from api.auth.jwt_handler import JWTHandler
from api.auth.auth_dependencies import get_current_user, security
from api.auth.rate_limiter import RateLimiter

logger = logging.getLogger("api.auth")
router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

@router.post("/register", status_code=201)
async def register(body: RegisterRequest, db_session = Depends(get_db)):
    if not db_session:
        raise HTTPException(500, detail={"error": "db_not_connected", "message": "데이터베이스가 구성되지 않았습니다."})
        
    repo = UserRepository(db_session)
    
    # 1. 아이디(username) 중복 체크
    existing_user = await repo.get_user_by_username(body.username)
    if existing_user:
        raise HTTPException(409, detail={"error": "username_exists", "message": "이미 사용 중인 아이디입니다."})
        
    # 2. 이메일 중복 체크 (이메일이 제공된 경우)
    if body.email:
        existing_email = await repo.get_user_by_email(body.email)
        if existing_email:
            raise HTTPException(409, detail={"error": "email_exists", "message": "이미 가입된 이메일입니다."})

    try:
        hashed_pw = pwd_context.hash(body.password)
        user = await repo.create_user(
            username=body.username, 
            hashed_password=hashed_pw, 
            email=body.email,
            name=body.name, 
            tier="free"
        )
        logger.info(f"[Auth] New user registered: {user.username}")
        return {"message": "회원가입이 완료되었습니다.", "user_id": user.id}
    except Exception as e:
        logger.error(f"[Auth] Registration failed: {e}")
        raise HTTPException(500, detail={"error": "internal_error", "message": "회원가입 처리 중 오류가 발생했습니다."})


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db_session = Depends(get_db)):
    if not db_session:
        raise HTTPException(500, detail={"error": "db_not_connected", "message": "데이터베이스가 구성되지 않았습니다."})

    repo = UserRepository(db_session)
    user = await repo.get_user_by_username(body.username)
    
    if not user or not pwd_context.verify(body.password, user.hashed_password):
        raise HTTPException(401, detail={"error": "invalid_credentials", "message": "아이디 또는 비밀번호가 올바르지 않습니다."})

    jwt_handler = JWTHandler()
    access_token = jwt_handler.create_access_token(
        user_id=user.id, 
        username=user.username, 
        tier=user.tier, 
        role=user.role,
        email=user.email
    )
    refresh_token, jti, expires_at = jwt_handler.create_refresh_token(user.id)

    await repo.save_refresh_token(user_id=user.id, jti=jti, expires_at=expires_at)
    logger.info(f"[Auth] User logged in: {user.username}")

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=jwt_handler.config.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    credentials = Depends(security),
    redis_client = Depends(get_redis),
    db_session = Depends(get_db)
):
    if not credentials:
        raise HTTPException(401, detail={"error": "token_missing", "message": "인증 토큰이 필요합니다."})
        
    jwt_handler = JWTHandler()
    payload = jwt_handler.verify_token(credentials.credentials, expected_type="refresh")

    if not db_session:
        raise HTTPException(500, detail={"error": "db_not_connected", "message": "데이터베이스 연결 오류."})
        
    repo = UserRepository(db_session)
    
    if redis_client:
        is_revoked = await redis_client.get(f"token:revoked:{payload.jti}")
        if is_revoked:
            raise HTTPException(401, detail={"error": "token_revoked", "message": "이미 로그아웃된 토큰입니다."})
            
    from sqlalchemy import select
    from api.db.models import RefreshToken
    result = await db_session.execute(select(RefreshToken).where(RefreshToken.jti == payload.jti))
    db_token = result.scalar_one_or_none()
    
    if not db_token or db_token.is_revoked:
        raise HTTPException(401, detail={"error": "token_revoked", "message": "서버에서 폐기되었거나 유효하지 않은 토큰입니다."})

    user = await repo.get_user(payload.sub)
    if not user:
        raise HTTPException(401, detail={"error": "user_not_found", "message": "사용자를 찾을 수 없습니다."})

    new_access = jwt_handler.create_access_token(
        user_id=user.id, 
        username=user.username, 
        tier=user.tier, 
        role=user.role,
        email=user.email
    )
    return TokenResponse(
        access_token=new_access, 
        refresh_token=credentials.credentials, 
        expires_in=jwt_handler.config.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )


@router.post("/logout")
async def logout(
    request: Request,
    credentials = Depends(security),
    redis_client = Depends(get_redis)
):
    if not credentials:
         return {"message": "이미 로그아웃되었습니다."}
         
    try:
        jwt_handler = JWTHandler()
        payload = jwt_handler.verify_token(credentials.credentials, expected_type="refresh")

        if redis_client:
            ttl = int(payload.exp - time.time())
            if ttl > 0:
                await redis_client.set(f"token:revoked:{payload.jti}", "1", ex=ttl)
                
        db_session_factory = getattr(request.app.state, "db_session_factory", None)
        if db_session_factory:
            from sqlalchemy import update
            from api.db.models import RefreshToken
            async with db_session_factory() as session:
                await session.execute(
                    update(RefreshToken).where(RefreshToken.jti == payload.jti).values(is_revoked=True)
                )
                await session.commit()
                
        logger.info(f"[Auth] Token revoked (Logout): {payload.sub}")
    except Exception:
        pass

    return {"message": "로그아웃되었습니다."}


@router.get("/me", response_model=UserResponse)
async def get_me(
    user = Depends(get_current_user),
    redis_client = Depends(get_redis),
):
    usage = {"monthly_usage": 0, "monthly_limit": 10}
    if redis_client:
        limiter = RateLimiter(redis_client)
        usage = await limiter.get_usage_info(user.id, user.tier)
        
    created_at = getattr(user, "created_at", datetime.now(timezone.utc))
    
    return UserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        name=user.name,
        tier=user.tier,
        monthly_usage=usage["monthly_usage"],
        monthly_limit=usage["monthly_limit"],
        created_at=created_at,
    )
