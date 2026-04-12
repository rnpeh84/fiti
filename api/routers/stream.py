"""
[용도]
가상 피팅 진행 상태를 실시간으로 스트리밍(SSE)하는 라우터.

[기능]
- GET `/{job_id}/stream`: Redis Pub/Sub을 구독하여 Worker가 발행하는 `progress`, `completed`, `failed` 이벤트를 클라이언트로 전달합니다.
"""

import asyncio
import json
import logging
import os
from fastapi import APIRouter, Query, Request, HTTPException, Depends
from fastapi.responses import StreamingResponse

from api.dependencies import get_redis
from api.auth.jwt_handler import JWTHandler

logger = logging.getLogger("api.stream")
router = APIRouter(prefix="/api/v1/tryon", tags=["stream"])

@router.get("/{job_id}/stream")
async def stream_progress(
    job_id: str,
    request: Request,
    token: str = Query(..., description="Access token (SSE 인증용)"),
    redis_client = Depends(get_redis),
):
    """SSE를 통한 실시간 진행률 스트리밍"""
    
    # 🚀 [2026-04-05] SSE 전용 인증 우회 로직 (개발 편의성)
    is_auth_disabled = os.getenv("AUTH_DISABLED", "false").lower() == "true"
    payload = None
    
    if is_auth_disabled and token == "dev":
        logger.info(f"[SSE] Bypass auth for job {job_id} (Dev mode)")
    else:
        try:
            jwt_handler = JWTHandler()
            payload = jwt_handler.verify_token(token, expected_type="access")
        except Exception as e:
            logger.warning(f"[SSE] Auth failed: {e}")
            raise HTTPException(status_code=401, detail="유효하지 않은 토큰입니다.")
        
    if redis_client is None:
        raise HTTPException(status_code=500, detail="Redis connection not available")

    # Job 존재 및 소유권 확인
    meta_raw = await redis_client.get(f"job:{job_id}:meta")
    if not meta_raw:
        # 🚨 [2026-04-05] Fix: meta가 없더라도 status가 있다면 스트림 허용 (방어적 설계)
        status_exists = await redis_client.exists(f"job:{job_id}:status")
        if not status_exists:
            raise HTTPException(status_code=404, detail={"error": "job_not_found", "message": "작업을 찾을 수 없습니다."})
    
    # 소유권 확인 (인증 활성 시에만)
    if not is_auth_disabled and payload:
        if meta_raw:
            meta = json.loads(meta_raw.decode("utf-8") if isinstance(meta_raw, bytes) else meta_raw)
            if meta.get("user_id") != payload.sub:
                raise HTTPException(status_code=403, detail="본인의 작업만 스트리밍할 수 있습니다.")

    async def event_generator():
        pubsub = redis_client.pubsub()
        await pubsub.subscribe(f"job:{job_id}:progress")
        logger.info(f"[API] Started SSE stream for job: {job_id}")

        try:
            # 스트림 시작 전 이미 완료/실패되었는지 확인
            status = await redis_client.get(f"job:{job_id}:status")
            status_str = status.decode("utf-8") if isinstance(status, bytes) else status
            
            if status_str == "completed":
                result = await redis_client.get(f"job:{job_id}:result")
                result_str = result.decode("utf-8") if isinstance(result, bytes) else result
                yield f"event: done\ndata: {result_str}\n\n"
                return
            elif status_str == "failed":
                yield f'event: error\ndata: {{"step":"failed","error":"Job previously failed"}}\n\n'
                return

            heartbeat_counter = 0
            while True:
                if await request.is_disconnected():
                    logger.info(f"[API] Client disconnected SSE stream for {job_id}")
                    break

                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                
                if message and message["type"] == "message":
                    data_str = message["data"].decode("utf-8") if isinstance(message["data"], bytes) else message["data"]
                    
                    # 🚀 [2026-04-05] Fix: 이벤트 타입 매핑 최적화 (Progress -> Done/Error)
                    try:
                        data = json.loads(data_str)
                        step = data.get("step")
                        
                        if step == "completed":
                            yield f"event: done\ndata: {data_str}\n\n"
                            logger.info(f"[SSE] Job {job_id} completed, sent 'done' event")
                            break
                        elif step == "failed":
                            yield f"event: error\ndata: {data_str}\n\n"
                            logger.info(f"[SSE] Job {job_id} failed, sent 'error' event")
                            break
                        else:
                            yield f"event: progress\ndata: {data_str}\n\n"
                    except Exception as parse_err:
                        logger.error(f"[SSE] JSON parse error: {parse_err}")
                        yield f"event: progress\ndata: {data_str}\n\n"
                else:
                    heartbeat_counter += 1
                    if heartbeat_counter % 10 == 0:
                        yield ": heartbeat\n\n"

        except Exception as e:
            logger.error(f"[API] Error in SSE stream for {job_id}: {e}")
            yield f'event: error\ndata: {{"step":"failed","error":"Stream interrupted"}}\n\n'
        finally:
            await pubsub.unsubscribe(f"job:{job_id}:progress")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
