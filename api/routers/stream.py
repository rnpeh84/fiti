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
    
    # 🚨 QA 8차 지적사항 해결: 보안 구멍 차단 (실제 JWT 검증 적용)
    try:
        jwt_handler = JWTHandler()
        payload = jwt_handler.verify_token(token, expected_type="access")
    except Exception:
        if os.getenv("AUTH_DISABLED", "false").lower() != "true":
            raise HTTPException(status_code=401, detail="유효하지 않은 토큰입니다.")
        
    # 🚨 QA 8차 지적사항 해결: 매 요청마다 새 연결을 생성하지 않고 의존성 주입된 Pool 재사용
    if redis_client is None:
        raise HTTPException(status_code=500, detail="Redis connection not available")

    # Job 존재 및 소유권 확인 (보안 강화)
    meta_raw = await redis_client.get(f"job:{job_id}:meta")
    if not meta_raw:
        raise HTTPException(status_code=404, detail={"error": "job_not_found", "message": "작업을 찾을 수 없습니다."})
    
    # [추가 보안] 작업 요청자와 스트림 요청자가 일치하는지 확인 (Auth 활성화 시)
    if os.getenv("AUTH_DISABLED", "false").lower() != "true":
        import json
        meta = json.loads(meta_raw)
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
                    yield f"event: progress\ndata: {data_str}\n\n"
                    
                    # 완료/실패 시 스트림 종료
                    import json
                    data = json.loads(data_str)
                    if data.get("step") in ("completed", "failed"):
                        break
                else:
                    heartbeat_counter += 1
                    if heartbeat_counter % 10 == 0:
                        yield ": heartbeat\n\n"

        except Exception as e:
            logger.error(f"[API] Error in SSE stream for {job_id}: {e}")
            yield f'event: error\ndata: {{"step":"failed","error":"Stream interrupted"}}\n\n'
        finally:
            await pubsub.unsubscribe(f"job:{job_id}:progress")
            # 🚨 QA 8차 지적사항 해결: Pool을 닫지(close) 않고 구독만 해제하여 성능 유지

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
