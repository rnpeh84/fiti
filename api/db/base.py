"""
[용도]
SQLAlchemy 비동기 엔진 및 세션 팩토리 설정.

[기능]
- 환경변수에 설정된 `DATABASE_URL`을 사용하여 SQLAlchemy 비동기 엔진(Engine) 생성.
- 테이블이 없을 경우 자동으로 생성(초기 개발용 `init_db`).
"""

import os
import logging
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

logger = logging.getLogger("api.db")

def create_db_engine():
    # SQLite 기본값 또는 환경변수의 URL
    url = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///app/data/db/fiti.db")

    # SQLite 디렉토리 자동 생성
    if "sqlite" in url:
        db_path = url.replace("sqlite+aiosqlite:///", "")
        os.makedirs(os.path.dirname(db_path), exist_ok=True)

    engine = create_async_engine(url, echo=False)
    return engine

def create_session_factory(engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)

async def init_db(engine):
    """
    모델 정의를 바탕으로 테이블 자동 생성.
    (네이티브 개발 편의성을 위해 PostgreSQL 포함 모든 환경에서 실행되도록 수정)
    """
    from api.db.models import Base
    try:
        async with engine.begin() as conn:
            # 테이블이 이미 존재하면 건너뜁니다.
            await conn.run_sync(Base.metadata.create_all)
        logger.info("[DB] Database tables initialized or verified successfully.")
    except Exception as e:
        logger.error(f"[DB] Error initializing database: {e}")
        # 초기화 실패는 치명적이므로 예외를 다시 던집니다.
        raise

