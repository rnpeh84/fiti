"""
[용도]
RateLimiter (Sliding Window 분당 통제 및 월간 한도) 단위 테스트.

[기능]
- Redis 파이프라인 Mocking을 통한 Sliding Window 알고리즘 초과/통과 검증.
- 429 Too Many Requests 예외 발생 여부 테스트.
"""

import pytest
import time
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException
from api.auth.rate_limiter import RateLimiter

@pytest.fixture
def mock_redis_pipeline():
    redis = AsyncMock()
    pipe = AsyncMock()
    # 파이프라인의 execute 결과 모사: [zrem_count, zadd_count, total_count, expire_result]
    pipe.execute = AsyncMock(return_value=[0, 1, 1, True])
    redis.pipeline = lambda: pipe
    redis.zrangebyscore = AsyncMock(return_value=[b"1600000000.0:12345"])
    redis.get = AsyncMock(return_value=b"5")
    return redis

@pytest.mark.asyncio
async def test_rate_limiter_minute_pass(mock_redis_pipeline):
    # 분당 2회 제한인 Free 티어에서, 현재 카운트가 1회인 경우 통과해야 함
    limiter = RateLimiter(mock_redis_pipeline)
    
    # 예외가 발생하지 않으면 통과
    await limiter.check_minute_limit("user-1", "free")

@pytest.mark.asyncio
async def test_rate_limiter_minute_exceed(mock_redis_pipeline):
    # 파이프라인 execute 결과로 현재 윈도우 내 요청 수가 3개(limit 2 초과)라고 모사
    pipe = mock_redis_pipeline.pipeline()
    pipe.execute = AsyncMock(return_value=[0, 1, 3, True])
    
    limiter = RateLimiter(mock_redis_pipeline)
    
    with pytest.raises(HTTPException) as exc_info:
        await limiter.check_minute_limit("user-1", "free")
        
    assert exc_info.value.status_code == 429
    assert exc_info.value.detail["error"] == "rate_limit_exceeded"
    assert "분당 2회 제한을 초과했습니다" in exc_info.value.detail["message"]

@pytest.mark.asyncio
async def test_rate_limiter_monthly_quota_exceed(mock_redis_pipeline):
    # 월간 한도 10회인데, Redis에서 이미 10회 사용했다고 모사
    mock_redis_pipeline.get = AsyncMock(return_value=b"10")
    
    limiter = RateLimiter(mock_redis_pipeline)
    
    with pytest.raises(HTTPException) as exc_info:
        await limiter.check_monthly_quota("user-1", "free")
        
    assert exc_info.value.status_code == 429
    assert exc_info.value.detail["error"] == "monthly_quota_exceeded"
