"""
[용도]
초기 E2E 테스트 및 파이프라인 검증을 위한 더미(Dummy) 단계 구현.

[기능]
- 실제 GPU 모델 로딩이나 추론 없이 일정 시간(비동기 흉내)을 지연시킨 후 성공 처리.
- 파이프라인 데이터(Context)가 다음 단계로 온전히 넘어가는지, Progress 콜백이 정상 작동하는지 확인.
"""

import time
import shutil
import logging
from engine.interfaces import PipelineStep, PipelineContext

logger = logging.getLogger("engine.dummy")

class DummyInferenceStep(PipelineStep):
    """
    GPU 추론 대신, 인물 사진을 그대로 결과로 복사하고 3초를 소모하는 더미 스텝.
    """
    name = "dummy_inference"
    progress_range = (0, 100)

    def execute(self, ctx: PipelineContext) -> PipelineContext:
        logger.info(f"[DummyStep] Processing job {ctx.job_id}...")
        
        # 가상의 처리 시간
        for i in range(1, 4):
            time.sleep(1)
            logger.debug(f"[DummyStep] Processing... {i}s")
            
        # 결과를 단순히 원본 복사
        import os
        from pathlib import Path
        
        result_dir = Path(f"/app/data/results/{ctx.job_id}")
        # 호스트 경로 지원용 (개발 환경)
        if not result_dir.exists() and "app" not in str(Path.cwd()):
             result_dir = Path(f"./data/results/{ctx.job_id}")
             
        result_dir.mkdir(parents=True, exist_ok=True)
        final_path = result_dir / "result.jpg"
        
        try:
            shutil.copy(ctx.person_image_path, str(final_path))
            ctx.final_image_path = str(final_path)
            ctx.qa_scores = {"dummy_metric": {"score": 1.0, "threshold": 0.5, "passed": True}}
            ctx.qa_passed = True
        except Exception as e:
            logger.error(f"[DummyStep] Failed to copy mock image: {e}")
            raise

        logger.info(f"[DummyStep] Finished processing job {ctx.job_id}")
        return ctx
