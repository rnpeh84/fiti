"""
[용도]
테스트에 필요한 공통 Fixture 및 Mock 객체를 제공합니다.

[기능]
- `mock_redis`: 실제 Redis 연결 없이 큐, 캐시, Pub/Sub 테스트를 가능하게 하는 AsyncMock.
- `mock_storage`: 로컬/S3 파일 저장 테스트 시 IO 병목을 제거하는 AsyncMock.
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from pathlib import Path

FIXTURES_DIR = Path(__file__).parent / "fixtures"

@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()

@pytest.fixture
def mock_redis():
    redis = AsyncMock()
    redis.get = AsyncMock(return_value=None)
    redis.set = AsyncMock(return_value=True)
    redis.lpush = AsyncMock(return_value=1)
    redis.brpop = AsyncMock(return_value=None)
    redis.publish = AsyncMock(return_value=1)
    redis.pipeline = MagicMock()
    return redis

@pytest.fixture
def mock_storage():
    storage = AsyncMock()
    storage.save = AsyncMock(return_value="/data/uploads/test/person.jpg")
    storage.load = AsyncMock(return_value=b"fake_image_data")
    storage.exists = AsyncMock(return_value=True)
    return storage
