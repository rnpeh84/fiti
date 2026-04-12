"""
[용도]
인증 및 과금 정책을 강제하는 FastAPI 의존성(Dependencies).

[기능]
- `get_current_user`: HTTPBearer 토큰을 파싱하여 DB에서 유저 객체를 반환. (개발 모드 시 우회)
- `check_rate_limit`: `RateLimiter`를 호출하여 분당/월간 티어 제한 검증 (Job 생성 라우터 등에서 필수 사용).
- 🚨 6차 지적사항 해결: 아이디(username) 기반 유저 식별 로직 반영.
"""

import os
from dataclasses import dataclass
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError
from typing import Optional

from api.auth.jwt_handler import JWTHandler
from api.auth.rate_limiter import RateLimiter
from api.db.repositories import UserRepository
from api.dependencies import get_db, get_redis

security = HTTPBearer(auto_error=False)

@dataclass
class DevUser:
    """인증 비활성화(개발 모드) 시 반환되는 더미 최고 권한 유저"""
    id: str = "dev-user"
    username: str = "dev_admin"
    email: Optional[str] = "dev@local"
    tier: str = "enterprise"
    role: str = "admin"
    name: str = "Developer"


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db_session = Depends(get_db)
):
    """
    현재 접속 중인 사용자(JWT)를 식별하여 반환합니다.
    """
    # 🚀 [2026-04-05] 개발 모드 대응: DB 기반 실제 유저 반환
    if os.getenv("AUTH_DISABLED", "false").lower() == "true":
        if db_session:
            repo = UserRepository(db_session)
            # Seed 로직에서 생성한 admin 계정을 기본값으로 사용
            user = await repo.get_user_by_username("admin")
            if user:
                return user
        return DevUser()

    if credentials is None:
        raise HTTPException(401, detail={"error": "token_missing", "message": "인증 토큰이 필요합니다."})

    try:
        jwt_handler = JWTHandler()
        payload = jwt_handler.verify_token(credentials.credentials, expected_type="access")
    except JWTError:
        raise HTTPException(401, detail={"error": "token_invalid", "message": "유효하지 않거나 만료된 토큰입니다."})

    if db_session is None:
         # DB가 연결되지 않은 경우 토큰 정보로부터 더미 유저 생성
         return DevUser(
             id=payload.sub, 
             username=getattr(payload, "username", "unknown"),
             email=payload.email, 
             tier=payload.tier, 
             role=payload.role
         )
         
    repo = UserRepository(db_session)
    user = await repo.get_user(payload.sub)
    if not user:
        raise HTTPException(401, detail={"error": "user_not_found", "message": "사용자를 찾을 수 없습니다."})

    return user


async def check_rate_limit(
    user = Depends(get_current_user),
    redis_client = Depends(get_redis)
):
    """사용자의 티어에 따른 API 호출 속도/수량 제한을 검증합니다."""
    if redis_client is None:
        return
        
    limiter = RateLimiter(redis_client)
    await limiter.check_minute_limit(user.id, user.tier)
    await limiter.check_monthly_quota(user.id, user.tier)


async def require_admin(user = Depends(get_current_user)):
    """관리자 권한을 가진 사용자만 접근하도록 제한합니다."""
    if user.role != "admin":
        raise HTTPException(403, detail={"error": "forbidden", "message": "관리자 권한이 필요합니다."})
    return user
