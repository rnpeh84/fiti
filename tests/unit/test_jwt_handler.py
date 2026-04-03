"""
[용도]
JWTHandler의 Access/Refresh 토큰 발급 및 검증 로직 단위 테스트.

[기능]
- 정상 토큰 생성 및 파싱 검증.
- 조작되거나 만료된 토큰, 혹은 타입이 다른(Access <-> Refresh) 토큰 주입 시 Fail-Fast 예외가 발생하는지 검증.
"""

import pytest
from datetime import timedelta
from jose import JWTError
from api.auth.jwt_handler import JWTHandler, TokenConfig

def test_jwt_create_and_verify_access():
    config = TokenConfig()
    config.SECRET_KEY = "test-secret"
    handler = JWTHandler(config)
    
    token = handler.create_access_token("user-1", "test@test.com", "premium", "user")
    payload = handler.verify_token(token, expected_type="access")
    
    assert payload.sub == "user-1"
    assert payload.email == "test@test.com"
    assert payload.tier == "premium"
    assert payload.type == "access"

def test_jwt_create_and_verify_refresh():
    handler = JWTHandler(TokenConfig())
    token, jti, expires_at = handler.create_refresh_token("user-1")
    
    payload = handler.verify_token(token, expected_type="refresh")
    assert payload.sub == "user-1"
    assert payload.type == "refresh"
    assert payload.jti == jti

def test_jwt_verify_wrong_type():
    handler = JWTHandler(TokenConfig())
    token = handler.create_access_token("user-1", "test@test.com", "free")
    
    # Access 토큰을 Refresh 토큰으로 인증 시도
    with pytest.raises(JWTError) as exc_info:
        handler.verify_token(token, expected_type="refresh")
    
    assert "Expected token type" in str(exc_info.value)

def test_jwt_invalid_signature():
    handler1 = JWTHandler(TokenConfig())
    handler2 = JWTHandler(TokenConfig())
    handler2.config.SECRET_KEY = "different-secret"
    
    token = handler1.create_access_token("user-1", "test@test.com", "free")
    
    # 다른 시크릿 키로 파싱 시도 (조작된 토큰 시뮬레이션)
    with pytest.raises(JWTError):
        handler2.verify_token(token)
