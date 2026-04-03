"""
[용도]
AI 추론 및 후처리가 완료된 메모리 상의 이미지를 로컬 또는 스토리지에 최종 저장하는 단계.

[기능]
- `ctx.postprocessed_image` (또는 `ctx.result_image`)를 디스크에 저장합니다.
- 저장된 파일의 절대 경로를 `ctx.final_image_path`에 업데이트하여 API가 클라이언트에 전달할 수 있게 합니다.
"""

import os
import logging
from pathlib import Path
from engine.interfaces import PipelineStep, PipelineContext, PipelineStepError

logger = logging.getLogger("engine.save_result")

class SaveResultStep(PipelineStep):
    name = "save_result"
    progress_range = (90, 95)

    def execute(self, ctx: PipelineContext) -> PipelineContext:
        logger.info(f"[SaveResultStep] Saving final output for job {ctx.job_id}")

        try:
            # 후처리 이미지가 우선, 없으면 메인 추론 이미지 사용
            final_img = ctx.postprocessed_image or ctx.result_image
            if final_img is None:
                raise ValueError("저장할 결과 이미지가 파이프라인 컨텍스트에 존재하지 않습니다.")

            # 🚨 QA 5차 지적사항 해결: Config-Driven 원칙을 지켜 하드코딩 제거
            storage_base = os.getenv("STORAGE_LOCAL_PATH", "/app/data")
            save_dir = Path(storage_base) / "results" / ctx.job_id
            
            # 로컬(호스트) 테스트 환경 대응 (상대 경로로 변환 시)
            if not save_dir.exists() and "app" not in str(Path.cwd().resolve()) and storage_base.startswith("/app"):
                 save_dir = Path("./data/results") / ctx.job_id

            save_dir.mkdir(parents=True, exist_ok=True)
            
            file_path = save_dir / "result.jpg"
            final_img.save(file_path, format="JPEG", quality=90)
            
            ctx.final_image_path = str(file_path)
            logger.info(f"[SaveResultStep] Successfully saved to {file_path}")

        except Exception as e:
            logger.exception(f"[SaveResultStep] Failed to save result image: {e}")
            raise PipelineStepError(
                self.name,
                f"최종 결과 저장 중 오류가 발생했습니다: {str(e)}",
                recoverable=False
            )

        return ctx
