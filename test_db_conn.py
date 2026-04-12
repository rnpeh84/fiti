
import asyncio
import os
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text
from dotenv import load_dotenv

async def check_db_connection():
    load_dotenv(override=True)
    url = os.getenv("DATABASE_URL")
    print(f"[TEST] Attempting to connect to: {url}")
    
    try:
        engine = create_async_engine(url)
        async with engine.connect() as conn:
            # 1. 연결 테스트
            result = await conn.execute(text("SELECT 1"))
            print("[SUCCESS] Connection established!")
            
            # 2. 테이블 목록 조회 (PostgreSQL 전용)
            result = await conn.execute(text("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'public';"))
            tables = result.fetchall()
            print(f"[INFO] Existing tables: {[t[0] for t in tables]}")
            
        await engine.dispose()
    except Exception as e:
        print(f"[FAILURE] Database check failed: {e}")
        print("\n[ADVICE] Check if 'asyncpg' is installed: pip install asyncpg")
        print("[ADVICE] Check if Docker container 'fiti-db' is running.")

if __name__ == "__main__":
    asyncio.run(check_db_connection())
