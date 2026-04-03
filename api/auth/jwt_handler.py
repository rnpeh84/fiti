"""
[용도]
사용자 인증에 사용되는 JWT 발급 및 검증 핸들러입니다.

[기능]
- `access` 토큰(수명 짧음)과 `refresh` 토큰(수명 긺)의 발급을 처리.
- `jti`를 포함하여 `refresh` 토큰의 블랙리스트 무효화 기능을 지원.
- 🚨 6차 지적사항 해결: 아이디(username) 기반 클레임 구조로 변경.
"""

import os
import uuid
import logging
from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError
from pydantic import BaseModel
from typing import Optional

logger = logging.getLogger("api.auth.jwt")

class TokenConfig:
    SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "dev-secret-must-change-in-production-min-32chars")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440 # 개발 편의를 위해 24시간으로 임시 확장
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

class TokenPayload(BaseModel):
    sub: str  # user_id
    username: str = ""
    email: Optional[str] = None
    tier: str = "free"
    role: str = "user"
    type: str
    jti: Optional[str] = None

class JWTHandler:
    def __init__(self, config: TokenConfig = None):
        self.config = config or TokenConfig()

    def create_access_token(self, user_id: str, username: str, tier: str, role: str = "user", email: Optional[str] = None) -> str:
        payload = {
            "sub": user_id,
            "username": username,
            "email": email,
            "tier": tier,
            "role": role,
            "type": "access",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=self.config.ACCESS_TOKEN_EXPIRE_MINUTES),
        }
        return jwt.encode(payload, self.config.SECRET_KEY, algorithm=self.config.ALGORITHM)

    def create_refresh_token(self, user_id: str) -> tuple[str, str, datetime]:
        """(token, jti, expires_at) 반환."""
        jti = str(uuid.uuid4())
        expires_at = datetime.now(timezone.utc) + timedelta(days=self.config.REFRESH_TOKEN_EXPIRE_DAYS)
        payload = {
            "sub": user_id,
            "type": "refresh",
            "jti": jti,
            "iat": datetime.now(timezone.utc),
            "exp": expires_at,
        }
        token = jwt.encode(payload, self.config.SECRET_KEY, algorithm=self.config.ALGORITHM)
        return token, jti, expires_at

    def verify_token(self, token: str, expected_type: str = "access") -> TokenPayload:
        try:
            payload = jwt.decode(token, self.config.SECRET_KEY, algorithms=[self.config.ALGORITHM])
            if payload.get("type") != expected_type:
                raise JWTError(f"Expected token type '{expected_type}', got '{payload.get('type')}'")
            return TokenPayload(**payload)
        except JWTError as e:
            logger.warning(f"[JWT] Token verification failed: {e}")
            raise
