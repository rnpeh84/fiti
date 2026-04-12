# spec/03 — 인증·인가·과금 상세 설계

> 이 문서는 `api/auth/` 및 과금 관련 설계를 정의합니다.
> JWT 흐름, 티어 체계, Rate Limiting, Priority Queue, 관련 DB 스키마를 포함합니다.

---

## 1. 인증 흐름 (JWT)

### 1.1 토큰 구조

**Access Token** (수명: 15분)
```json
{
    "sub": "user-uuid-1234",
    "username": "johndoe",
    "email": "user@example.com",
    "tier": "free",
    "role": "user",
    "iat": 1700000000,
    "exp": 1700000900,
    "type": "access"
}
```

**Refresh Token** (수명: 7일)
```json
{
    "sub": "user-uuid-1234",
    "iat": 1700000000,
    "exp": 1700604800,
    "type": "refresh",
    "jti": "refresh-unique-id"
}
```

### 1.2 흐름도

```
[회원가입]
POST /api/v1/auth/register { username, password, email?, name? }
  → 아이디 중복 체크 및 비밀번호 해싱 (bcrypt)
  → email은 선택 사항 (제공 시 중복 체크 수행)
  → DB에 User 생성 (tier: "free")
  → 201 Created

[로그인]
POST /api/v1/auth/login { username, password }
  → 아이디 및 비밀번호 검증
  → Access Token (username 포함) + Refresh Token 발급
  → 200 { access_token, refresh_token, expires_in: 900 }
```
[API 호출]
POST /api/v1/tryon
  Header: Authorization: Bearer <access_token>
  → get_current_user 디펜던시가 토큰 검증

[토큰 갱신]
POST /api/v1/auth/refresh
  Header: Authorization: Bearer <refresh_token>
  → Refresh Token 검증 (type == "refresh", 미만료, DB에서 revoke 안됨)
  → 새 Access Token 발급
  → 200 { access_token, expires_in: 900 }

[로그아웃]
POST /api/v1/auth/logout
  → Refresh Token의 jti를 Redis 블랙리스트에 추가 (남은 TTL만큼)
```

### 1.3 JWT Handler — `api/auth/jwt_handler.py`

```python
# api/auth/jwt_handler.py
import uuid
from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError
from pydantic import BaseModel

class TokenConfig:
    SECRET_KEY: str             # 환경변수에서 로드
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

class TokenPayload(BaseModel):
    sub: str
    email: str
    tier: str
    role: str
    type: str                   # "access" | "refresh"
    jti: str | None = None      # refresh token only

class JWTHandler:
    def __init__(self, config: TokenConfig):
        self.config = config

    def create_access_token(self, user_id: str, email: str, tier: str, role: str = "user") -> str:
        payload = {
            "sub": user_id,
            "email": email,
            "tier": tier,
            "role": role,
            "type": "access",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=self.config.ACCESS_TOKEN_EXPIRE_MINUTES),
        }
        return jwt.encode(payload, self.config.SECRET_KEY, algorithm=self.config.ALGORITHM)

    def create_refresh_token(self, user_id: str) -> tuple[str, str]:
        """(token, jti) 반환. jti는 블랙리스트 관리에 사용."""
        jti = str(uuid.uuid4())
        payload = {
            "sub": user_id,
            "type": "refresh",
            "jti": jti,
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(days=self.config.REFRESH_TOKEN_EXPIRE_DAYS),
        }
        token = jwt.encode(payload, self.config.SECRET_KEY, algorithm=self.config.ALGORITHM)
        return token, jti

    def verify_token(self, token: str, expected_type: str = "access") -> TokenPayload:
        """토큰 검증. 실패 시 JWTError raise."""
        payload = jwt.decode(token, self.config.SECRET_KEY, algorithms=[self.config.ALGORITHM])
        if payload.get("type") != expected_type:
            raise JWTError(f"Expected token type '{expected_type}', got '{payload.get('type')}'")
        return TokenPayload(**payload)
```

### 1.4 Auth Dependencies — `api/auth/auth_dependencies.py`

```python
# api/auth/auth_dependencies.py
import os
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError
from api.auth.jwt_handler import JWTHandler
from api.auth.rate_limiter import RateLimiter

security = HTTPBearer(auto_error=False)

async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    redis = Depends(get_redis),
    db = Depends(get_db),
):
    """JWT Access Token에서 사용자 추출.
    AUTH_DISABLED=true이면 개발용 더미 사용자 반환."""

    # 개발 모드: 인증 우회
    if os.getenv("AUTH_DISABLED", "false").lower() == "true":
        return DevUser(id="dev-user", email="dev@local", tier="premium", role="admin")

    if credentials is None:
        raise HTTPException(401, detail={"error": "token_missing", "message": "인증 토큰이 필요합니다."})

    try:
        jwt_handler = JWTHandler(get_token_config())
        payload = jwt_handler.verify_token(credentials.credentials, expected_type="access")
    except JWTError as e:
        raise HTTPException(401, detail={"error": "token_invalid", "message": "유효하지 않거나 만료된 토큰입니다."})

    user = await db.get_user(payload.sub)
    if not user:
        raise HTTPException(401, detail={"error": "user_not_found", "message": "사용자를 찾을 수 없습니다."})

    return user

async def check_rate_limit(
    user = Depends(get_current_user),
    redis = Depends(get_redis),
):
    """분당 + 월간 사용량 체크"""
    limiter = RateLimiter(redis)
    await limiter.check_minute_limit(user.id, user.tier)
    await limiter.check_monthly_quota(user.id, user.tier)

async def require_admin(user = Depends(get_current_user)):
    """관리자 권한 체크"""
    if user.role != "admin":
        raise HTTPException(403, detail={"error": "forbidden", "message": "관리자 권한이 필요합니다."})
    return user
```

### 1.5 개발 모드 인증 우회

```python
# 개발용 더미 사용자
from dataclasses import dataclass

@dataclass
class DevUser:
    id: str = "dev-user"
    email: str = "dev@local"
    tier: str = "premium"
    role: str = "admin"
    name: str = "Developer"
```

환경변수 `AUTH_DISABLED=true` 설정 시 모든 인증이 우회되며, 최고 권한의 더미 사용자가 사용됩니다.

---

## 2. 티어 및 과금 체계

### 2.1 티어 정의

| 티어 | 월 피팅 횟수 | 분당 요청 | 해상도 | 우선 큐 | 가격 (KRW) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **free** | 10 | 2 | 512px | normal | ₩0 |
| **basic** | 100 | 10 | 1024px | normal | ₩9,900/월 |
| **premium** | 500 | 30 | 1024px + upscale | priority | ₩29,900/월 |
| **enterprise** | 무제한 | 100 | 1024px + upscale | priority | 별도 협의 |

### 2.2 티어별 기능 차등

```python
# config/tiers.yaml (코드가 아닌 설정으로 관리)
tiers:
  free:
    monthly_limit: 10
    rate_per_minute: 2
    max_resolution: 512
    upscale_enabled: false
    queue: "job_queue:normal"
    watermark: true

  basic:
    monthly_limit: 100
    rate_per_minute: 10
    max_resolution: 1024
    upscale_enabled: false
    queue: "job_queue:normal"
    watermark: false

  premium:
    monthly_limit: 500
    rate_per_minute: 30
    max_resolution: 1024
    upscale_enabled: true
    queue: "job_queue:priority"
    watermark: false

  enterprise:
    monthly_limit: 999999
    rate_per_minute: 100
    max_resolution: 1024
    upscale_enabled: true
    queue: "job_queue:priority"
    watermark: false
```

API 서버는 Job 발행 시 `user.tier`를 확인하여 해상도 제한, 큐 선택, 워터마크 설정을 Job 메타에 포함합니다.

---

## 3. Rate Limiting — `api/auth/rate_limiter.py`

### 3.1 Sliding Window 알고리즘

고정 윈도우(Fixed Window)는 윈도우 경계에서 2배 트래픽이 허용되는 문제가 있으므로, **Sliding Window** 방식을 채택합니다.

```
[고정 윈도우 문제]
분당 10회 제한 시:
  |------ 1분 ------||------ 1분 ------|
  .........10회      10회..........
             ↑ 이 구간에 20회 통과 가능

[Sliding Window]
현재 시점 기준 60초 이내 요청만 카운트
→ 어떤 시점에서든 분당 10회 초과 불가
```

### 3.2 구현

```python
# api/auth/rate_limiter.py
import time
import yaml
from fastapi import HTTPException

class RateLimiter:
    def __init__(self, redis, tiers_config_path: str = "config/tiers.yaml"):
        self.redis = redis
        with open(tiers_config_path) as f:
            self.tiers = yaml.safe_load(f)["tiers"]

    def _get_tier_config(self, tier: str) -> dict:
        return self.tiers.get(tier, self.tiers["free"])

    async def check_minute_limit(self, user_id: str, tier: str):
        """분당 요청 수 체크 (Redis Sorted Set 기반 Sliding Window)"""
        config = self._get_tier_config(tier)
        limit = config["rate_per_minute"]
        now = time.time()
        key = f"rate:minute:{user_id}"

        pipe = self.redis.pipeline()
        pipe.zremrangebyscore(key, 0, now - 60)       # 60초 지난 요청 제거
        pipe.zadd(key, {f"{now}:{id(now)}": now})      # 현재 요청 추가 (고유 멤버)
        pipe.zcard(key)                                 # 현재 윈도우 내 요청 수
        pipe.expire(key, 120)                           # 키 TTL 120초
        results = await pipe.execute()

        count = results[2]
        if count > limit:
            retry_after = 60 - (now - float((await self.redis.zrangebyscore(key, "-inf", "+inf", start=0, num=1))[0].split(":")[0]))
            raise HTTPException(429, detail={
                "error": "rate_limit_exceeded",
                "message": f"분당 {limit}회 제한을 초과했습니다. {int(retry_after)}초 후 다시 시도해주세요.",
                "retry_after_seconds": int(retry_after),
                "tier": tier,
                "current_count": count,
                "limit": limit,
            })

    async def check_monthly_quota(self, user_id: str, tier: str):
        """월간 사용량 체크 (Redis 카운터)"""
        config = self._get_tier_config(tier)
        limit = config["monthly_limit"]
        month_key = f"usage:monthly:{user_id}:{time.strftime('%Y-%m')}"

        current = await self.redis.get(month_key)
        current = int(current or 0)

        if current >= limit:
            raise HTTPException(429, detail={
                "error": "monthly_quota_exceeded",
                "message": f"월 {limit}회 사용량을 모두 소진했습니다.",
                "current_usage": current,
                "monthly_limit": limit,
                "tier": tier,
                "upgrade_url": "/pricing",
            })

    async def increment_monthly_usage(self, user_id: str):
        """추론 완료 후 사용량 +1 (Worker가 호출)"""
        month_key = f"usage:monthly:{user_id}:{time.strftime('%Y-%m')}"
        await self.redis.incr(month_key)
        await self.redis.expire(month_key, 60 * 60 * 24 * 35)  # 35일 TTL

    async def get_usage_info(self, user_id: str, tier: str) -> dict:
        """현재 사용량 정보 반환 (/auth/me에서 사용)"""
        config = self._get_tier_config(tier)
        month_key = f"usage:monthly:{user_id}:{time.strftime('%Y-%m')}"
        current = int(await self.redis.get(month_key) or 0)
        return {
            "monthly_usage": current,
            "monthly_limit": config["monthly_limit"],
            "remaining": max(0, config["monthly_limit"] - current),
        }
```

---

## 4. Priority Queue

### 4.1 큐 구조

```
Redis Lists:
  job_queue:priority   ← premium, enterprise 사용자 작업
  job_queue:normal     ← free, basic 사용자 작업
```

### 4.2 API에서 큐 선택

```python
# api/routers/tryon.py 내부
tier_config = load_tier_config(user.tier)
queue_name = tier_config["queue"]  # "job_queue:priority" 또는 "job_queue:normal"
await redis.lpush(queue_name, json.dumps(job_data))
```

### 4.3 Worker에서 큐 소비

```python
# engine/worker.py
# BRPOP은 리스트 순서대로 우선 체크
_, raw = await self.redis.brpop(
    ["job_queue:priority", "job_queue:normal"],
    timeout=1
)
```

`BRPOP`은 첫 번째 키(priority)에 데이터가 있으면 그것을 먼저 반환합니다. priority가 비어있으면 normal에서 가져옵니다. 추가 코드 없이 Redis의 기본 동작으로 우선순위가 보장됩니다.

---

## 5. Auth 라우터 — `api/routers/auth.py`

```python
# api/routers/auth.py
from fastapi import APIRouter, Depends, HTTPException
from passlib.context import CryptContext
from api.schemas.auth import RegisterRequest, LoginRequest, TokenResponse, UserResponse

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

@router.post("/register", status_code=201)
async def register(
    body: RegisterRequest,
    db = Depends(get_db),
):
    # 중복 이메일 체크
    existing = await db.get_user_by_email(body.email)
    if existing:
        raise HTTPException(409, detail={"error": "email_exists", "message": "이미 가입된 이메일입니다."})

    # 사용자 생성
    hashed_pw = pwd_context.hash(body.password)
    user = await db.create_user(
        email=body.email,
        hashed_password=hashed_pw,
        name=body.name,
        tier="free",
    )
    return {"message": "회원가입이 완료되었습니다.", "user_id": user.id}


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    db = Depends(get_db),
):
    user = await db.get_user_by_email(body.email)
    if not user or not pwd_context.verify(body.password, user.hashed_password):
        raise HTTPException(401, detail={"error": "invalid_credentials", "message": "이메일 또는 비밀번호가 올바르지 않습니다."})

    jwt_handler = JWTHandler(get_token_config())
    access_token = jwt_handler.create_access_token(user.id, user.email, user.tier, user.role)
    refresh_token, jti = jwt_handler.create_refresh_token(user.id)

    # Refresh Token의 jti를 DB에 저장 (로그아웃 시 블랙리스트용)
    await db.save_refresh_token(user_id=user.id, jti=jti)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=900,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    credentials = Depends(security),
    redis = Depends(get_redis),
    db = Depends(get_db),
):
    jwt_handler = JWTHandler(get_token_config())
    payload = jwt_handler.verify_token(credentials.credentials, expected_type="refresh")

    # 블랙리스트 체크
    is_revoked = await redis.get(f"token:revoked:{payload.jti}")
    if is_revoked:
        raise HTTPException(401, detail={"error": "token_revoked", "message": "이미 로그아웃된 토큰입니다."})

    user = await db.get_user(payload.sub)
    if not user:
        raise HTTPException(401, detail={"error": "user_not_found", "message": "사용자를 찾을 수 없습니다."})

    new_access = jwt_handler.create_access_token(user.id, user.email, user.tier, user.role)
    return TokenResponse(access_token=new_access, refresh_token=credentials.credentials, expires_in=900)


@router.post("/logout")
async def logout(
    credentials = Depends(security),
    redis = Depends(get_redis),
):
    jwt_handler = JWTHandler(get_token_config())
    payload = jwt_handler.verify_token(credentials.credentials, expected_type="refresh")

    # Refresh Token의 jti를 블랙리스트에 추가
    ttl = int(payload.exp - time.time())
    if ttl > 0:
        await redis.set(f"token:revoked:{payload.jti}", "1", ex=ttl)

    return {"message": "로그아웃되었습니다."}


@router.get("/me", response_model=UserResponse)
async def get_me(
    user = Depends(get_current_user),
    redis = Depends(get_redis),
):
    limiter = RateLimiter(redis)
    usage = await limiter.get_usage_info(user.id, user.tier)
    return UserResponse(
        id=user.id,
        email=user.email,
        name=user.name,
        tier=user.tier,
        monthly_usage=usage["monthly_usage"],
        monthly_limit=usage["monthly_limit"],
        created_at=user.created_at,
    )
```

---

## 6. 보안 고려사항

| 항목 | 대응 |
| :--- | :--- |
| 비밀번호 저장 | bcrypt 단방향 해싱 (salt 자동) |
| JWT 시크릿 | 환경변수 (`JWT_SECRET_KEY`), `.env`에 관리, 최소 32자 랜덤 |
| Refresh Token 탈취 | jti 블랙리스트 + 짧은 Access Token 수명(15분) |
| Rate Limit 우회 | user_id 기반 (IP가 아닌 인증된 사용자 단위) |
| SSE 토큰 노출 | Query param 전달 (HTTPS 필수), 상용에서는 쿠키 전환 검토 |
| CORS | 개발: `*`, 상용: 허용 도메인 명시 |
| SQL Injection | SQLAlchemy ORM 사용 (파라미터 바인딩) |

---

## 7. 확장 포인트

| 확장 시나리오 | 변경 범위 |
| :--- | :--- |
| OAuth 로그인 (Google, Kakao) | `api/auth/`에 OAuth provider 추가, `/auth/oauth/{provider}` 라우터 |
| 결제 연동 (Toss, Stripe) | `api/routers/billing.py` 추가, 결제 완료 시 tier 업그레이드 |
| API Key 인증 (B2B) | `api/auth/`에 API Key 검증 로직 추가, `auth_dependencies.py` 분기 |
| 티어 추가/변경 | `config/tiers.yaml` 수정만으로 반영 (코드 변경 없음) |
