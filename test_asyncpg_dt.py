import asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import Column, String, DateTime, MetaData, Table
from datetime import datetime, timezone

metadata = MetaData()
test_table = Table(
    'test_dt', metadata,
    Column('id', String, primary_key=True),
    Column('created_at', DateTime) # Naive
)

async def test():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(metadata.create_all)
        # SQLite accepts aware dt and converts to string usually, but let's check.
        await conn.execute(test_table.insert().values(id="1", created_at=datetime.now(timezone.utc)))
    print("SQLite Success")

asyncio.run(test())
