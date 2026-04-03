"""
[용도]
FastAPI 라우터에 주입할 공통 의존성(Dependencies)을 정의합니다.

[기능]
- `Request.app.state`에 바인딩된 전역 리소스(Redis, Storage, DB)를 라우터로 전달합니다.
- `get_db`는 비동기 제너레이터를 이용해 각 HTTP 요청 생명주기에 매칭되는 데이터베이스 세션을 할당합니다.
"""

from fastapi import Request
from api.storage.base import StorageBackend

async def get_redis(request: Request):
    """애플리케이션 전역 Redis 연결 풀을 반환합니다."""
    return getattr(request.app.state, "redis", None)

async def get_db(request: Request):
    """
    HTTP 요청 단위의 DB 세션을 반환합니다.
    세션 팩토리를 통해 생성되며 요청 종료 시 자동 반환됩니다.
    """
    session_factory = getattr(request.app.state, "db_session_factory", None)
    if not session_factory:
        # Phase 1 더미 환경 등 DB가 아직 구성되지 않았을 때의 Fallback
        yield None
        return

    async with session_factory() as session:
        yield session

def get_storage(request: Request) -> StorageBackend:
    """환경에 맞게 구성된 StorageBackend 인스턴스를 반환합니다."""
    return getattr(request.app.state, "storage", None)
