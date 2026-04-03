"""
[용도]
인증(Auth) 관련 데이터 검증을 위한 Pydantic 스키마 모듈.

[기능]
- 회원가입(`RegisterRequest`), 로그인(`LoginRequest`), 응답 토큰 및 유저 정보를 엄격하게 검증.
- `Field` 제약 조건을 통해 잘못된 입력을 API 레벨(422)에서 원천 차단.
- 🚨 6차 지적사항 해결: 아이디(username)를 이메일 대신 순수 문자열로 사용, 이메일은 선택 옵션으로 전환.
"""

from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime

class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=4, max_length=20, pattern=r"^[a-zA-Z0-9_-]+$")
    password: str = Field(..., min_length=8)
    email: Optional[EmailStr] = None
    name: Optional[str] = None

class LoginRequest(BaseModel):
    username: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = 900

class UserResponse(BaseModel):
    id: str
    username: str
    email: Optional[str]
    name: Optional[str]
    tier: str
    monthly_usage: int
    monthly_limit: int
    created_at: datetime
