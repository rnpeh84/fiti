"""
[용도]
파이프라인 단계를 조율하는 오케스트레이터입니다.

[기능]
- `PipelineStep` 리스트를 순차적으로 실행합니다.
- 모델 레지스트리를 통해 각 단계에 필요한 모델을 미리 로드합니다.
- 진행 상태(Progress)를 비동기 콜백을 통해 발행합니다.
- 에러 발생 시 `PipelineStepError`의 `recoverable` 속성을 확인하여 재추론 여부를 결정하는 기반을 제공합니다.
"""

import time
import logging
from typing import Callable, Optional
from engine.interfaces import PipelineStep, PipelineContext, PipelineStepError
from engine.registry import ModelRegistry

logger = logging.getLogger("engine.pipeline")

class PipelineOrchestrator:
    def __init__(
        self,
        registry: ModelRegistry,
        progress_callback: Optional[Callable] = None,
    ):
        self.registry = registry
        self.progress_callback = progress_callback
        self._steps: list[PipelineStep] = []

    def add_step(self, step: PipelineStep) -> "PipelineOrchestrator":
        self._steps.append(step)
        return self

    async def run(self, ctx: PipelineContext) -> PipelineContext:
        """전체 파이프라인을 실행합니다."""
        return await self.run_from(ctx, start_index=0)

    async def run_from(self, ctx: PipelineContext, start_step_name: Optional[str] = None, start_index: int = 0) -> PipelineContext:
        """특정 지점부터 파이프라인을 실행합니다. (재추론용)"""
        
        if start_step_name:
            start_index = next((i for i, s in enumerate(self._steps) if s.name == start_step_name), 0)
            
        logger.info(f"[Pipeline] Starting job {ctx.job_id} from step index {start_index}")

        for i in range(start_index, len(self._steps)):
            step = self._steps[i]
            step_start = time.time()

            try:
                # 1. GPU 모델 사전 로드
                for model_id in step.get_required_models():
                    self.registry.ensure_loaded(model_id)

                # 2. 진행 상태 발행
                start_pct, end_pct = step.progress_range
                await self._emit_progress(step.name, start_pct)

                # 3. 단계 실행
                logger.debug(f"[Pipeline] Executing step: {step.name}")
                ctx.registry = self.registry # 🚨 QA 4차 지적 해결: 의존성 주입
                ctx = step.execute(ctx)

                # 4. 타이밍 기록
                elapsed_ms = int((time.time() - step_start) * 1000)
                ctx.timing[step.name] = elapsed_ms

                # 5. 불필요한 GPU 모델 즉각 해제 (다음 단계에서 필요하지 않은 경우)
                if step.requires_gpu():
                    for model_id in step.get_required_models():
                        if not self._next_step_needs(step, model_id):
                            self.registry.release(model_id)

                # 6. 완료 상태 발행
                await self._emit_progress(f"{step.name}_done", end_pct)
                logger.info(f"[Pipeline] Step '{step.name}' completed in {elapsed_ms}ms")

            except PipelineStepError as e:
                ctx.errors.append({"step": e.step_name, "error": e.message})
                await self._emit_progress("failed", 0, error=e.message)
                logger.error(f"[Pipeline] Step '{step.name}' failed: {e.message}")

                if not e.recoverable:
                    raise  # 복구 불가 에러: 파이프라인 즉시 중단
                
                break # 복구 가능 에러: Worker에서 catch 후 재추론 시도하도록 break

            except Exception as e:
                ctx.errors.append({"step": step.name, "error": str(e)})
                await self._emit_progress("failed", 0, error=str(e))
                logger.exception(f"[Pipeline] Unexpected error in '{step.name}'")
                raise

        return ctx

    def _next_step_needs(self, current_step: PipelineStep, model_id: str) -> bool:
        """바로 다음 단계에서 동일한 모델이 필요한지 확인 (VRAM 최적화용)"""
        found_current = False
        for step in self._steps:
            if step is current_step:
                found_current = True
                continue
            if found_current:
                if model_id in step.get_required_models():
                    return True
                break
        return False

    async def _emit_progress(self, step: str, pct: int, **extra):
        if self.progress_callback:
            try:
                await self.progress_callback(step=step, pct=pct, **extra)
            except Exception as e:
                logger.warning(f"[Pipeline] Failed to emit progress callback: {e}")