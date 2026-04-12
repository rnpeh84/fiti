"""
[용도]
AI 엔진 워커(Worker) 프로세스의 메인 루프.

[기능]
- Redis 큐(`job_queue:priority`, `job_queue:normal`)에서 비동기로 대기하며 작업을 수신.
- 작업 수신 시 `PipelineOrchestrator`를 호출하여 AI 추론을 실행.
- 추론 중 발생한 이벤트(진행 상태, 성공, 실패)를 Redis Pub/Sub을 통해 API 서버로 전달.
- 에러 발생 시 재시도 로직(`retry`) 처리 및 예외 상황에 대한 안전한 복구.
"""

import json
import time  # 🚨 QA 3차 지적 해결: 전역 임포트로 이동
import logging
import asyncio
import signal
import os
from dotenv import load_dotenv

# .env 로드 (Native 구동 시 필수, 기존 환경변수 덮어쓰기 강제)
load_dotenv(override=True)

from engine.interfaces import PipelineContext, PipelineStepError
from engine.registry import ModelRegistry
from engine.orchestrator import PipelineOrchestrator

try:
    import redis.asyncio as redis
except ImportError:
    redis = None

logger = logging.getLogger("engine.worker")

class InferenceWorker:
    def __init__(self, redis_url: str):
        self.redis_url = redis_url
        self._running = True
        self.redis_client = None
        self.registry = ModelRegistry()
        
        # 🚀 [2026-04-05] YAML 기반 동적 모델 등록 (Config-Driven)
        from engine.config_loader import get_models_config
        from engine.steps.preprocessor import DensePoseModel, SAM2Model
        from engine.steps.kolors_runner import KolorsVTONModel
        from engine.steps.postprocessor import GFPGANModel
        
        config_data = get_models_config()
        models_cfg = config_data.get("models", {})
        
        # 모델 ID와 Runner 클래스 매핑 (실물 대조 완료)
        runner_map = {
            "densepose": DensePoseModel,
            "sam2": SAM2Model,
            "kolors-vton": KolorsVTONModel,
            "face-restorer": GFPGANModel
        }
        
        for model_id, runner_cls in runner_map.items():
            if model_id in models_cfg:
                logger.info(f"[Worker] Registering model from YAML: {model_id}")
                self.registry.register(runner_cls(models_cfg[model_id]))
            else:
                logger.warning(f"[Worker] Model '{model_id}' found in map but missing in models.yaml")

        # Pipeline orchestrator 설정
        self.orchestrator = PipelineOrchestrator(
            registry=self.registry,
            progress_callback=self._emit_progress
        )
        
        # [수정] Phase 2~4: 실제 파이프라인 모듈 등록
        from engine.steps.input_validator import InputValidatorStep
        from engine.steps.preprocessor import PreProcessorStep
        from engine.steps.kolors_runner import KolorsRunnerStep
        from engine.steps.postprocessor import PostProcessorStep
        from engine.steps.save_result import SaveResultStep
        
        self.orchestrator.add_step(InputValidatorStep())
        self.orchestrator.add_step(PreProcessorStep())
        self.orchestrator.add_step(KolorsRunnerStep())
        self.orchestrator.add_step(PostProcessorStep())
        self.orchestrator.add_step(SaveResultStep()) # 🚨 QA 지적: 저장 스텝 추가!

        # DB 엔진 설정 (Worker에서 상태 업데이트용)
        import os
        from api.db.base import create_db_engine, create_session_factory
        try:
            self.db_engine = create_db_engine()
            self.db_session_factory = create_session_factory(self.db_engine)
        except Exception as e:
            logger.error(f"[Worker] Failed to initialize DB engine: {e}")
            self.db_session_factory = None

        # Graceful shutdown 시그널 핸들링
        signal.signal(signal.SIGTERM, self._handle_shutdown)
        signal.signal(signal.SIGINT, self._handle_shutdown)

    def _handle_shutdown(self, signum, frame):
        logger.warning("[Worker] Shutdown signal received. Will exit after current job.")
        self._running = False

    async def connect(self):
        if not redis:
            logger.error("[Worker] redis package not installed.")
            return False
        
        try:
            self.redis_client = redis.from_url(self.redis_url)
            await self.redis_client.ping()
            logger.info("[Worker] Connected to Redis successfully.")
            return True
        except Exception as e:
            logger.error(f"[Worker] Failed to connect to Redis: {e}")
            return False

    async def _emit_progress(self, step: str, pct: int, **extra):
        """진행 상태를 Redis Pub/Sub으로 발행"""
        if not hasattr(self, '_current_job_id') or not self._current_job_id:
            return
            
        channel = f"job:{self._current_job_id}:progress"
        # 이제 전역 time을 안전하게 사용 가능
        message = json.dumps({"step": step, "pct": pct, "ts": time.time(), **extra})
        
        try:
            await self.redis_client.publish(channel, message)
        except Exception as e:
            logger.error(f"[Worker] Failed to publish progress for {self._current_job_id}: {e}")

    async def _update_db_status(self, job_id: str, status: str, result_path: str = None, error_msg: str = None, time_ms: int = None, retry_count: int = 0):
        """Worker에서 PostgreSQL DB로 작업 상태를 동기화합니다."""
        if not self.db_session_factory:
            return
            
        from api.db.repositories import JobRepository
        from api.db.models import JobStatus
        
        status_map = {
            "processing": JobStatus.PROCESSING,
            "completed": JobStatus.COMPLETED,
            "failed": JobStatus.FAILED
        }
        
        db_status = status_map.get(status)
        if not db_status: return
            
        try:
            async with self.db_session_factory() as session:
                repo = JobRepository(session)
                kwargs = {}
                if result_path: kwargs["result_image_path"] = result_path
                if error_msg: kwargs["error_message"] = error_msg
                if time_ms is not None: kwargs["inference_time_ms"] = time_ms
                
                # datetime은 __import__ 대신 표준 권장 방식을 위해 수정 가능하나, 의존성 격리를 위해 유지
                import datetime
                if status == "completed": kwargs["completed_at"] = datetime.datetime.now(datetime.timezone.utc)
                if status == "processing": kwargs["started_at"] = datetime.datetime.now(datetime.timezone.utc)
                kwargs["retry_count"] = retry_count
                
                await repo.update_job_status(job_id, db_status, **kwargs)
        except Exception as e:
            logger.error(f"[Worker] Failed to sync DB status for job {job_id}: {e}")

    # 🚨 QA 3차 지적 해결: 중복 코드를 깔끔하게 날리고 하나로 통합
    async def process_job(self, job: dict):
        """단일 작업을 처리하고, 예외 및 재추론을 관리합니다."""
        start_time = time.time()
        job_id = job.get("job_id")
        if not job_id:
            logger.error("[Worker] Received job without job_id")
            return

        self._current_job_id = job_id
        logger.info(f"[Worker] Processing job {job_id}")
        
        ctx = PipelineContext(
            job_id=job_id,
            person_image_path=job.get("person_path", ""),
            garment_image_path=job.get("garment_path", ""),
            garment_type_override=job.get("garment_type")
        )

        max_retries = 2
        retry_from_step = None

        for attempt in range(max_retries + 1):
            try:
                # 상태 업데이트 (Redis & DB 동기화)
                await self.redis_client.set(f"job:{job_id}:status", "processing", ex=7200)
                await self._update_db_status(job_id, "processing", retry_count=attempt)

                if retry_from_step:
                    logger.info(f"[Worker] Retrying job {job_id} from {retry_from_step} (Attempt {attempt}/{max_retries})")
                    ctx.inference_params["seed_offset"] = attempt * 42
                    ctx = await self.orchestrator.run_from(ctx, start_step_name=retry_from_step)
                else:
                    ctx = await self.orchestrator.run(ctx)
                
                # 성공 처리
                elapsed_ms = int((time.time() - start_time) * 1000)
                logger.info(f"[Worker] Job {job_id} completed successfully in {elapsed_ms}ms.")
                
                # 🚨 QA 6차 지적사항 해결: 원시적인 replace 문자열 조작 폐기, pathlib 기반 안전한 상대 경로 추출
                final_path = ctx.final_image_path or ""
                storage_base = os.getenv("STORAGE_LOCAL_PATH", "/app/data")
                
                try:
                    import pathlib
                    f_path = pathlib.Path(final_path).resolve()
                    b_path = pathlib.Path(storage_base).resolve()
                    
                    if b_path in f_path.parents:
                        rel_path = f_path.relative_to(b_path)
                        result_url = f"/static/{rel_path.as_posix()}"
                    else:
                        result_url = final_path
                except Exception as e:
                    logger.warning(f"[Worker] Path parsing error, fallback to raw: {e}")
                    result_url = final_path

                result_data = {
                    "job_id": job_id,
                    "result_url": result_url,
                    "qa_scores": ctx.qa_scores,
                    "completed_at": time.time(),
                }
                
                pipe = self.redis_client.pipeline()
                pipe.set(f"job:{job_id}:result", json.dumps(result_data), ex=7200)
                pipe.set(f"job:{job_id}:status", "completed", ex=7200)
                await pipe.execute()
                
                # DB 동기화
                await self._update_db_status(job_id, "completed", result_path=result_url, time_ms=elapsed_ms, retry_count=attempt)
                await self._emit_progress("completed", 100, result_url=result_data["result_url"])
                
                # Rate Limiter: 월간 사용량 증가
                try:
                    from api.auth.rate_limiter import RateLimiter
                    limiter = RateLimiter(self.redis_client)
                    await limiter.increment_monthly_usage(job.get("user_id", "unknown"))
                except Exception as e:
                    logger.warning(f"[Worker] Failed to increment monthly usage for {job_id}: {e}")
                    
                break  # 성공 시 루프 종료

            except PipelineStepError as e:
                if e.recoverable and attempt < max_retries:
                    retry_from_step = e.step_name
                    logger.warning(f"[Worker] Job {job_id} recoverable error at {e.step_name}. Will retry. Error: {e.message}")
                    
                    # 🚨 QA 5차 지적사항 해결: OOM 대응을 위해 모든 오염된 VRAM 캐시를 강제 초기화(Purge)
                    logger.info("[Worker] Purging all VRAM to prevent cascaded OOM during retry...")
                    self.registry.release_all()
                    
                    await self._emit_progress("retrying", 50, detail=f"재추론 시도 ({attempt+1}/{max_retries})")
                    continue
                else:
                    logger.error(f"[Worker] Job {job_id} failed permanently at {e.step_name}. Error: {e.message}")
                    await self.redis_client.set(f"job:{job_id}:status", "failed", ex=7200)
                    await self._update_db_status(job_id, "failed", error_msg=e.message, retry_count=attempt)
                    await self._emit_progress("failed", 0, error=e.message)
                    break
            except Exception as e:
                logger.exception(f"[Worker] Unexpected error while processing job {job_id}")
                await self.redis_client.set(f"job:{job_id}:status", "failed", ex=7200)
                await self._update_db_status(job_id, "failed", error_msg="시스템 내부 오류가 발생했습니다.", retry_count=attempt)
                await self._emit_progress("failed", 0, error="시스템 내부 오류가 발생했습니다.")
                break

        self._current_job_id = None

    async def run_forever(self):
        logger.info("[Worker] Starting inference worker loop...")
        if not await self.connect():
            return
        
        while self._running:
            try:
                # 하트비트 갱신
                await self.redis_client.set("worker:heartbeat", str(time.time()), ex=60)
                
                # 큐 확인
                raw = await self.redis_client.brpop(
                    ["job_queue:priority", "job_queue:normal"],
                    timeout=1
                )
                
                if raw is None:
                    continue
                    
                queue_name, data = raw
                job_data = json.loads(data)
                
                await self.process_job(job_data)

            except Exception as e:
                logger.error(f"[Worker] Error in main loop: {e}")
                await asyncio.sleep(2)

        # 종료 처리
        logger.info("[Worker] Cleaning up resources...")
        self.registry.release_all()
        if self.redis_client:
            await self.redis_client.close()
        logger.info("[Worker] Exited gracefully.")

if __name__ == "__main__":
    import os
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    worker = InferenceWorker(redis_url=redis_url)
    asyncio.run(worker.run_forever())
