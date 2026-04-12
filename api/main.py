"""
[용도]
FastAPI 앱의 진입점이자 팩토리 함수가 포함된 메인 모듈.

[기능]
- 의존성 주입, CORS 설정, 예외 핸들러 등록.
- 전역 미들웨어를 통해 요청 ID(추적용) 및 응답 시간 로깅.
- `lifespan` 이벤트를 통한 Redis/DB/Storage 리소스 초기화.
"""

import time
import uuid
import logging
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

# .env 로드 (Native 구동 시 필수, 기존 환경변수 덮어쓰기 강제)
load_dotenv(override=True)

from api.errors.handlers import register_error_handlers
from api.db.base import create_db_engine, create_session_factory, init_db

# 로깅 기본 설정 (임시)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("api.access")

import os
try:
    import redis.asyncio as redis
except ImportError:
    redis = None
    
from api.storage.local_storage import LocalFileStorage

@asynccontextmanager
async def lifespan(app: FastAPI):
    """서버 시작 시 리소스 확보, 종료 시 안전하게 해제합니다."""
    logger.info("[API] Starting up FITI API server...")
    
    # Redis 초기화
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    if redis:
        app.state.redis = redis.from_url(redis_url)
    else:
        logger.error("[API] redis package not installed.")
        app.state.redis = None
        
    # DB 연동 (Phase 3)
    try:
        engine = create_db_engine()
        # 개발 환경용 자동 테이블 생성
        await init_db(engine)
        session_factory = create_session_factory(engine)
        app.state.db_session_factory = session_factory
        
        # 🚀 초기 데이터(Seed) 생성: 관리자 계정 등
        await seed_data(session_factory)
        
        logger.info("[API] Database engine initialized and seeded.")
    except Exception as e:
        logger.error(f"[API] Failed to initialize DB: {e}")
        app.state.db_session_factory = None

    # 스토리지 연동
    storage_path = os.getenv("STORAGE_LOCAL_PATH", "./data")
    app.state.storage = LocalFileStorage(base_path=storage_path)
    
    os.makedirs(storage_path, exist_ok=True)
    
    yield
    
    logger.info("[API] Shutting down FITI API server...")
    
    if getattr(app.state, "db_session_factory", None):
        engine = app.state.db_session_factory.kw['bind']
        await engine.dispose()
        logger.info("[API] Database connection pool disposed.")
        
    if getattr(app.state, "redis", None):
        await app.state.redis.close()
        logger.info("[API] Redis connection closed.")

async def seed_data(session_factory):
    """시스템 기동 시 초기 필수 데이터를 생성합니다."""
    from api.db.repositories import UserRepository
    from passlib.context import CryptContext
    from api.db.models import UserRole, UserTier
    
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    
    async with session_factory() as session:
        repo = UserRepository(session)
        # 1. 관리자 계정 존재 여부 확인
        admin = await repo.get_user_by_username("admin")
        if not admin:
            logger.info("[SEED] Creating default admin account...")
            try:
                await repo.create_user(
                    username="admin",
                    hashed_password=pwd_context.hash("admin1234"),
                    email="admin@fiti.ai",
                    name="System Admin",
                    tier=UserTier.ENTERPRISE,
                    role=UserRole.ADMIN
                )
                logger.info("[SEED] Default admin account created successfully.")
            except Exception as e:
                logger.error(f"[SEED] Failed to create admin account: {e}")
        else:
            logger.info("[SEED] Admin account already exists.")
            
        # 2. 개발용 기본 사용자(dev-user) 생성 (AUTH_DISABLED=true 대응)
        dev_user = await repo.get_user_by_username("dev-user")
        if not dev_user:
            logger.info("[SEED] Creating default dev-user account...")
            try:
                await repo.create_user(
                    username="dev-user",
                    hashed_password=pwd_context.hash("dev-pass"),
                    email="dev@fiti.ai",
                    name="Developer User",
                    tier=UserTier.PREMIUM,
                    role=UserRole.USER
                )
                logger.info("[SEED] Default dev-user account created successfully.")
            except Exception as e:
                logger.error(f"[SEED] Failed to create dev-user account: {e}")

def create_app() -> FastAPI:
    app = FastAPI(
        title="FITI Next-Gen API",
        version="0.1.0",
        lifespan=lifespan,
    )

    cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:8501").split(",")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    storage_path = os.getenv("STORAGE_LOCAL_PATH", "./data")
    os.makedirs(storage_path, exist_ok=True)
    app.mount("/static", StaticFiles(directory=storage_path), name="static")

    register_error_handlers(app)

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4())[:8])
        request.state.request_id = request_id
        start_time = time.time()
        try:
            response = await call_next(request)
            elapsed_ms = int((time.time() - start_time) * 1000)
            logger.info(f"[API] {request.method} {request.url.path} -> {response.status_code} ({elapsed_ms}ms) [ID:{request_id}]")
            response.headers["X-Request-ID"] = request_id
            return response
        except Exception as e:
            elapsed_ms = int((time.time() - start_time) * 1000)
            logger.error(f"[API] {request.method} {request.url.path} -> ERROR ({elapsed_ms}ms) [ID:{request_id}]")
            raise

    from api.routers import tryon, stream, auth
    app.include_router(auth.router)
    app.include_router(tryon.router)
    app.include_router(stream.router)

    @app.get("/health", tags=["health"])
    async def health_check():
        return {"status": "ok", "service": "fiti-api"}

    return app

app = create_app()
