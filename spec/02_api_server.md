# spec/02 — FastAPI 백엔드 API 서버 상세 설계

> 이 문서는 `api/` 디렉토리 전체의 설계를 정의합니다.
> 라우터 구조, Job 생명주기, SSE 스트리밍, 에러 핸들링, Pydantic 스키마를 포함합니다.

---

## 1. 앱 팩토리 — `api/main.py`

```python
# api/main.py
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

@asynccontextmanager
async def lifespan(app: FastAPI):
    """앱 시작/종료 시 리소스 관리"""
    # Startup
    app.state.redis = await create_redis_pool()
    app.state.db = await create_db_engine()
    app.state.storage = create_storage_backend()
    yield
    # Shutdown
    await app.state.redis.close()
    await app.state.db.dispose()

def create_app() -> FastAPI:
    app = FastAPI(
        title="FITI Next-Gen API",
        version="0.1.0",
        lifespan=lifespan,
    )

    # CORS (개발: 전체 허용, 상용: 도메인 제한)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # 상용: ["https://fiti.kr"]
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 전역 에러 핸들러
    register_error_handlers(app)

    # 라우터 등록
    from api.routers import tryon, stream, auth, admin, health
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(tryon.router)
    app.include_router(stream.router)
    app.include_router(admin.router)

    return app

app = create_app()
```

---

## 2. 라우터 구조

### 2.1 전체 엔드포인트 목록

| Method | Path | 설명 | 인증 | Rate Limit |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health` | 서버 상태 확인 | ✗ | ✗ |
| `GET` | `/health/worker` | Worker 연결 상태 | ✗ | ✗ |
| `POST` | `/api/v1/auth/register` | 회원가입 | ✗ | IP 기반 |
| `POST` | `/api/v1/auth/login` | 로그인 (JWT 발급) | ✗ | IP 기반 |
| `POST` | `/api/v1/auth/refresh` | 토큰 갱신 | Refresh Token | ✗ |
| `GET` | `/api/v1/auth/me` | 현재 사용자 정보 | Access Token | ✗ |
| `POST` | `/api/v1/tryon` | 피팅 작업 생성 | Access Token | ✓ 분당+월간 |
| `GET` | `/api/v1/tryon/{job_id}` | 작업 상태 조회 | Access Token | ✗ |
| `GET` | `/api/v1/tryon/{job_id}/result` | 결과 이미지 조회 | Access Token | ✗ |
| `GET` | `/api/v1/tryon/{job_id}/stream` | SSE 진행 상태 | Token (query) | ✗ |
| `GET` | `/api/v1/tryon/history` | 내 작업 이력 | Access Token | ✗ |
| `GET` | `/api/v1/admin/jobs` | 전체 작업 목록 (관리자) | Admin Token | ✗ |
| `GET` | `/api/v1/admin/stats` | 시스템 통계 (관리자) | Admin Token | ✗ |

### 2.2 `/api/v1/tryon` — 피팅 라우터

```python
# api/routers/tryon.py
import uuid
import json
from datetime import datetime, timezone
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from api.schemas.tryon import TryOnCreateResponse, TryOnStatusResponse, TryOnResultResponse
from api.auth.auth_dependencies import get_current_user, check_rate_limit
from api.dependencies import get_redis, get_storage, get_db

router = APIRouter(prefix="/api/v1/tryon", tags=["tryon"])

@router.post("/", response_model=TryOnCreateResponse, status_code=202)
async def create_tryon_job(
    person_image: UploadFile = File(..., description="인물 사진"),
    garment_image: UploadFile = File(..., description="의류 이미지"),
    garment_type: str | None = Form(None, description="의류 유형 (auto/top/bottom/dress/outer)"),
    user = Depends(get_current_user),
    _rate = Depends(check_rate_limit),
    redis = Depends(get_redis),
    storage = Depends(get_storage),
    db = Depends(get_db),
):
    """피팅 작업 생성.
    
    즉시 job_id를 반환하고, 추론은 Worker가 비동기 처리합니다.
    진행 상태는 /tryon/{job_id}/stream (SSE)으로 수신하세요.
    """
    job_id = str(uuid.uuid4())

    # 1) 이미지 저장
    person_path = await storage.save(
        await person_image.read(),
        f"uploads/{job_id}/person.jpg",
    )
    garment_path = await storage.save(
        await garment_image.read(),
        f"uploads/{job_id}/garment.jpg",
    )

    # 2) Job 메타데이터
    job_data = {
        "job_id": job_id,
        "user_id": user.id,
        "person_path": person_path,
        "garment_path": garment_path,
        "garment_type": garment_type,
        "status": "queued",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    # 3) Redis에 상태 저장 + 큐 투입
    await redis.set(f"job:{job_id}:meta", json.dumps(job_data), ex=7200)
    await redis.set(f"job:{job_id}:status", "queued", ex=7200)

    # 우선 큐 판단
    queue = "job_queue:priority" if user.tier in ("premium", "enterprise") else "job_queue:normal"
    await redis.lpush(queue, json.dumps(job_data))

    # 4) DB에 작업 이력 기록
    await db.create_job_record(job_id=job_id, user_id=user.id, status="queued")

    return TryOnCreateResponse(
        job_id=job_id,
        status="queued",
        stream_url=f"/api/v1/tryon/{job_id}/stream",
    )


@router.get("/{job_id}", response_model=TryOnStatusResponse)
async def get_tryon_status(
    job_id: str,
    user = Depends(get_current_user),
    redis = Depends(get_redis),
):
    """작업 상태 조회 (SSE 대신 폴링용 fallback)"""
    meta_raw = await redis.get(f"job:{job_id}:meta")
    if not meta_raw:
        raise HTTPException(404, detail="Job not found")

    meta = json.loads(meta_raw)
    if meta["user_id"] != user.id and user.role != "admin":
        raise HTTPException(403, detail="Not your job")

    status = await redis.get(f"job:{job_id}:status") or "unknown"
    return TryOnStatusResponse(job_id=job_id, status=status)


@router.get("/{job_id}/result", response_model=TryOnResultResponse)
async def get_tryon_result(
    job_id: str,
    user = Depends(get_current_user),
    redis = Depends(get_redis),
):
    """완료된 작업의 결과 조회"""
    result_raw = await redis.get(f"job:{job_id}:result")
    if not result_raw:
        raise HTTPException(404, detail="Result not ready or job not found")

    result = json.loads(result_raw)
    return TryOnResultResponse(**result)


@router.get("/history", response_model=list[TryOnStatusResponse])
async def get_tryon_history(
    page: int = 1,
    size: int = 20,
    user = Depends(get_current_user),
    db = Depends(get_db),
):
    """내 작업 이력 (페이지네이션)"""
    jobs = await db.get_user_jobs(user.id, page=page, size=size)
    return jobs
```

### 2.3 `/api/v1/tryon/{id}/stream` — SSE 스트리밍

```python
# api/routers/stream.py
import asyncio
import json
from fastapi import APIRouter, Query, HTTPException
from fastapi.responses import StreamingResponse
from api.dependencies import get_redis

router = APIRouter(prefix="/api/v1/tryon", tags=["stream"])

@router.get("/{job_id}/stream")
async def stream_progress(
    job_id: str,
    token: str = Query(..., description="Access token (SSE는 헤더 불가)"),
    redis = None,  # 직접 생성 (SSE는 Depends 패턴이 다름)
):
    """SSE 엔드포인트 — Redis Pub/Sub로부터 진행 상태를 실시간 전달합니다.
    
    EventSource 사용:
    ```js
    const es = new EventSource('/api/v1/tryon/{job_id}/stream?token=xxx');
    es.addEventListener('progress', (e) => console.log(JSON.parse(e.data)));
    es.addEventListener('done', (e) => { console.log('완료'); es.close(); });
    es.addEventListener('error', (e) => { console.log('실패'); es.close(); });
    ```
    """
    # 토큰 검증
    user = verify_token_from_query(token)
    if not user:
        raise HTTPException(401, detail="Invalid token")

    redis = await create_redis_connection()

    # Job 존재 확인
    exists = await redis.exists(f"job:{job_id}:meta")
    if not exists:
        await redis.close()
        raise HTTPException(404, detail="Job not found")

    async def event_generator():
        pubsub = redis.pubsub()
        await pubsub.subscribe(f"job:{job_id}:progress")

        try:
            # 이미 완료된 Job인지 먼저 확인
            status = await redis.get(f"job:{job_id}:status")
            if status == "completed":
                result = await redis.get(f"job:{job_id}:result")
                yield f"event: done\ndata: {result}\n\n"
                return
            if status == "failed":
                yield f'event: error\ndata: {{"step":"failed","error":"Job previously failed"}}\n\n'
                return

            heartbeat_counter = 0
            while True:
                message = await pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=1.0
                )
                if message and message["type"] == "message":
                    data = json.loads(message["data"])
                    event_type = "progress"
                    if data.get("step") == "completed":
                        event_type = "done"
                    elif data.get("step") == "failed":
                        event_type = "error"

                    yield f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

                    if event_type in ("done", "error"):
                        break
                else:
                    heartbeat_counter += 1
                    if heartbeat_counter % 10 == 0:  # 10초마다 heartbeat
                        yield ": heartbeat\n\n"
                    await asyncio.sleep(1)

        finally:
            await pubsub.unsubscribe(f"job:{job_id}:progress")
            await redis.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
```

### 2.4 `/health` — 헬스체크

```python
# api/routers/health.py
from fastapi import APIRouter, Depends
from api.dependencies import get_redis

router = APIRouter(tags=["health"])

@router.get("/health")
async def health():
    return {"status": "ok", "service": "fiti-api"}

@router.get("/health/worker")
async def worker_health(redis = Depends(get_redis)):
    """Worker 연결 상태 확인: 최근 heartbeat 체크"""
    last_heartbeat = await redis.get("worker:heartbeat")
    if last_heartbeat is None:
        return {"status": "disconnected", "detail": "No worker heartbeat found"}

    import time
    elapsed = time.time() - float(last_heartbeat)
    if elapsed > 30:
        return {"status": "stale", "detail": f"Last heartbeat {elapsed:.0f}s ago"}
    return {"status": "connected", "last_heartbeat_sec_ago": round(elapsed)}
```

---

## 3. Pydantic 스키마

### 3.1 TryOn 스키마 — `api/schemas/tryon.py`

```python
# api/schemas/tryon.py
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class TryOnCreateResponse(BaseModel):
    job_id: str
    status: str = "queued"
    stream_url: str

class TryOnStatusResponse(BaseModel):
    job_id: str
    status: str                            # queued | processing | completed | failed
    created_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None

class TryOnResultResponse(BaseModel):
    job_id: str
    result_url: str                        # 결과 이미지 경로/URL
    qa_scores: Optional[dict] = None       # {"ssim": 0.82, "lpips": 0.21, ...}
    completed_at: Optional[float] = None
    inference_time_ms: Optional[int] = None
```

### 3.2 Auth 스키마 — `api/schemas/auth.py`

```python
# api/schemas/auth.py
from pydantic import BaseModel, EmailStr, Field

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    name: Optional[str] = None

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = 900              # 15분

class UserResponse(BaseModel):
    id: str
    email: str
    name: Optional[str]
    tier: str                           # free | basic | premium | enterprise
    monthly_usage: int
    monthly_limit: int
    created_at: datetime
```

### 3.3 SSE 이벤트 스키마 — `api/schemas/events.py`

```python
# api/schemas/events.py
from pydantic import BaseModel
from typing import Optional

class ProgressEvent(BaseModel):
    """SSE로 전송되는 진행 상태 이벤트"""
    step: str
    pct: int                            # 0~100
    ts: float                           # Unix timestamp
    result_url: Optional[str] = None    # completed 시
    error: Optional[str] = None         # failed 시
    detail: Optional[str] = None        # 부가 정보
```

### 3.4 공통 에러 스키마 — `api/schemas/common.py`

```python
# api/schemas/common.py
from pydantic import BaseModel
from typing import Optional

class ErrorResponse(BaseModel):
    """통일된 에러 응답 형식"""
    error: str                          # 에러 코드 (machine-readable)
    message: str                        # 사용자 메시지 (한국어)
    detail: Optional[dict] = None       # 부가 정보

class PaginationParams(BaseModel):
    page: int = 1
    size: int = 20
```

---

## 4. 에러 핸들링 — `api/errors/handlers.py`

### 4.1 에러 코드 체계

| HTTP | 에러 코드 | 설명 |
| :--- | :--- | :--- |
| 400 | `invalid_input` | 요청 파라미터 오류 |
| 400 | `validation_failed` | 이미지 검증 실패 (입력 검증기) |
| 401 | `token_expired` | JWT 만료 |
| 401 | `token_invalid` | JWT 유효하지 않음 |
| 403 | `forbidden` | 권한 없음 |
| 404 | `job_not_found` | 작업 없음 |
| 404 | `result_not_ready` | 결과 미완료 |
| 429 | `rate_limit_exceeded` | 분당 요청 초과 |
| 429 | `monthly_quota_exceeded` | 월간 사용량 초과 |
| 500 | `inference_failed` | 추론 서버 에러 |
| 503 | `worker_unavailable` | Worker 미연결 |

### 4.2 전역 핸들러

```python
# api/errors/handlers.py
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from api.schemas.common import ErrorResponse

def register_error_handlers(app: FastAPI):
    
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        """HTTPException을 통일된 형식으로 변환"""
        detail = exc.detail if isinstance(exc.detail, dict) else {"error": "http_error", "message": str(exc.detail)}
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(
                error=detail.get("error", "http_error"),
                message=detail.get("message", str(exc.detail)),
                detail=detail.get("detail"),
            ).model_dump(),
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        """예상치 못한 에러: 상세 내용은 로그에만, 클라이언트에는 일반 메시지"""
        import logging
        logging.exception(f"Unhandled error: {exc}")
        return JSONResponse(
            status_code=500,
            content=ErrorResponse(
                error="internal_error",
                message="서버 내부 오류가 발생했습니다. 잠시 후 다시 시도해주세요.",
            ).model_dump(),
        )
```

---

## 5. 공통 의존성 — `api/dependencies.py`

```python
# api/dependencies.py
import os
from fastapi import Request
from api.storage.base import StorageBackend
from api.storage.local_storage import LocalFileStorage
from api.storage.s3_storage import S3Storage

async def get_redis(request: Request):
    """Redis 연결 풀 (앱 시작 시 생성됨)"""
    return request.app.state.redis

async def get_db(request: Request):
    """DB 세션"""
    return request.app.state.db

def get_storage(request: Request) -> StorageBackend:
    """환경에 따른 스토리지 백엔드"""
    return request.app.state.storage

def create_storage_backend() -> StorageBackend:
    """설정에 따라 스토리지 인스턴스 생성"""
    backend = os.getenv("STORAGE_BACKEND", "local")
    if backend == "local":
        return LocalFileStorage(base_path=os.getenv("STORAGE_LOCAL_PATH", "./data"))
    elif backend == "s3":
        return S3Storage(
            bucket=os.getenv("S3_BUCKET"),
            region=os.getenv("S3_REGION"),
        )
    else:
        raise ValueError(f"Unknown storage backend: {backend}")
```

---

## 6. 미들웨어

### 6.1 요청 ID 추적

```python
# api/main.py 내 미들웨어로 등록
import uuid

@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4())[:8])
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response
```

### 6.2 응답 시간 로깅

```python
import time, logging
logger = logging.getLogger("api.access")

@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    elapsed = int((time.time() - start) * 1000)
    logger.info(f"{request.method} {request.url.path} → {response.status_code} ({elapsed}ms)")
    return response
```

---

## 7. 확장 포인트

| 확장 시나리오 | 변경 범위 |
| :--- | :--- |
| 새 라우터 추가 | `api/routers/`에 파일 추가 → `main.py`에 등록 |
| 새 스토리지 백엔드 | `StorageBackend` 구현 → `dependencies.py` 분기 추가 |
| 새 인증 방식 (OAuth 등) | `api/auth/`에 provider 추가 → `auth_dependencies.py` 확장 |
| WebSocket 추가 (미래) | `api/routers/ws.py` 추가 (SSE와 병행 가능) |
| API 버전 관리 | `/api/v2/` prefix 라우터 추가 (v1 유지) |
