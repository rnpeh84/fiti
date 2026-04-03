import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# DB 모델 메타데이터 임포트
from api.db.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# target_metadata 속성에 Base.metadata 설정
target_metadata = Base.metadata

def get_url():
    # 환경 변수에서 DATABASE_URL을 가져오거나 기본 SQLite 사용
    return os.getenv("DATABASE_URL", "sqlite+aiosqlite:///app/data/db/fiti.db")

def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    configuration = config.get_section(config.config_ini_section)
    configuration["sqlalchemy.url"] = get_url()

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    # asyncio 엔진일 경우 동기식으로 감싸서 처리해야 함
    import asyncio
    from sqlalchemy.ext.asyncio import create_async_engine
    
    url = get_url()
    # asyncpg 등 비동기 드라이버 처리
    connectable = create_async_engine(url, poolclass=pool.NullPool)

    async def run_async_migrations():
        async with connectable.connect() as connection:
            await connection.run_sync(do_run_migrations)
        await connectable.dispose()

    def do_run_migrations(connection):
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()

    asyncio.run(run_async_migrations())
