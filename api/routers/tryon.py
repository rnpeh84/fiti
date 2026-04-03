"""
[용도]
가상 피팅(Try-On) 작업을 생성하고 결과를 조회하는 REST API 라우터.

[기능]
- POST `/`: 인물 및 의류 이미지 업로드, Job ID 발급, Redis 큐에 작업 투입.
- GET `/{job_id}`: 작업 상태 확인 (폴링 폴백용).
- GET `/{job_id}/result`: 작업 완료 후 최종 결과 반환.
"""

import uuid
import json
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException

from api.schemas.tryon import TryOnCreateResponse, TryOnStatusResponse, TryOnResultResponse
from api.dependencies import get_redis, get_storage, get_db
from api.auth.auth_dependencies import get_current_user, check_rate_limit
from api.db.repositories import JobRepository
from api.auth.rate_limiter import RateLimiter

logger = logging.getLogger("api.tryon")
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
    db_session = Depends(get_db),
):
    """
    피팅 작업을 생성하고, 비동기 처리를 위해 큐에 넣습니다.
    (JWT 토큰 기반 인증 및 Rate Limit 통과 필수)
    """
    job_id = str(uuid.uuid4())
    logger.info(f"[API] Creating tryon job: {job_id} for user {user.id}")

    # 1. 파일 저장 (Storage) - 🚨 QA 6차 지적 해결: 메모리 폭식(OOM) 방지 Chunk 스트리밍
    try:
        person_path = await storage.save_stream(person_image, f"uploads/{job_id}/person.jpg")
        garment_path = await storage.save_stream(garment_image, f"uploads/{job_id}/garment.jpg")
    except Exception as e:
        logger.error(f"[API] Failed to save uploaded files for {job_id}: {e}")
        raise HTTPException(status_code=500, detail={"error": "storage_error", "message": "파일 저장에 실패했습니다."})

    # 2. DB에 작업 기록 (Job 생명주기 트래킹 용도)
    if db_session:
        try:
            repo = JobRepository(db_session)
            await repo.create_job(
                job_id=job_id,
                user_id=user.id,
                person_path=person_path,
                garment_path=garment_path,
                garment_type=garment_type
            )
        except Exception as e:
            logger.error(f"[API] Failed to save Job in DB: {e}")
            # DB가 실패해도(예외처리) 서비스 지속성을 위해 진행할 수 있음
            pass

    # 3. Redis에 메타데이터 및 상태 저장
    job_data = {
        "job_id": job_id,
        "user_id": user.id,
        "person_path": person_path,
        "garment_path": garment_path,
        "garment_type": garment_type,
        "status": "queued",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    try:
        await redis.set(f"job:{job_id}:meta", json.dumps(job_data), ex=7200)
        await redis.set(f"job:{job_id}:status", "queued", ex=7200)
        
        # 유저 티어에 따른 우선순위 큐(Priority Queue) 판별
        limiter = RateLimiter(redis)
        tier_config = limiter.get_tier_config(user.tier)
        queue_name = tier_config.get("queue", "job_queue:normal")
        
        await redis.lpush(queue_name, json.dumps(job_data))
        logger.info(f"[API] Job {job_id} pushed to {queue_name}")
    except Exception as e:
        logger.error(f"[API] Failed to enqueue job {job_id} to Redis: {e}")
        raise HTTPException(status_code=500, detail={"error": "queue_error", "message": "작업 큐 등록에 실패했습니다."})

    return TryOnCreateResponse(
        job_id=job_id,
        status="queued",
        stream_url=f"/api/v1/tryon/{job_id}/stream",
    )


@router.get("/{job_id}", response_model=TryOnStatusResponse)
async def get_tryon_status(
    job_id: str,
    redis = Depends(get_redis),
):
    """특정 작업의 현재 상태를 반환합니다."""
    meta_raw = await redis.get(f"job:{job_id}:meta")
    if not meta_raw:
        raise HTTPException(status_code=404, detail={"error": "job_not_found", "message": "해당 작업을 찾을 수 없습니다."})

    meta = json.loads(meta_raw)
    status = await redis.get(f"job:{job_id}:status")
    
    return TryOnStatusResponse(
        job_id=job_id,
        status=status.decode("utf-8") if isinstance(status, bytes) else (status or "unknown"),
        created_at=datetime.fromisoformat(meta["created_at"]) if "created_at" in meta else None,
    )


@router.get("/{job_id}/result", response_model=TryOnResultResponse)
async def get_tryon_result(
    job_id: str,
    redis = Depends(get_redis),
):
    """작업이 완료된 경우 최종 결과 데이터를 반환합니다."""
    result_raw = await redis.get(f"job:{job_id}:result")
    if not result_raw:
        raise HTTPException(status_code=404, detail={"error": "result_not_ready", "message": "아직 결과가 준비되지 않았거나 작업이 존재하지 않습니다."})

    result = json.loads(result_raw)
    return TryOnResultResponse(**result)
