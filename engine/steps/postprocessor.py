"""
[용도]
Kolors-VTON 추론 이후, 생성된 이미지의 얼굴 영역을 원본 화질로 복원(Face Restoration)하는 단계.

[기능]
- 라이선스 문제(CodeFormer 배제)에 따라 Apache 2.0 라이선스인 GFPGAN을 사용합니다.
- 메인 추론으로 인해 손상되거나 변형된 얼굴을 복원하고 해상도를 업스케일링합니다.
"""

import gc
import logging
import numpy as np
from PIL import Image

try:
    import torch
    import cv2
    # from gfpgan import GFPGANer # 실제 적용 시 주석 해제
except ImportError:
    torch = None
    cv2 = None

from engine.interfaces import PipelineStep, PipelineContext, PipelineStepError, ModelRunner
from engine.config_loader import get_models_config

logger = logging.getLogger("engine.postprocessor")

class GFPGANModel(ModelRunner):
    
    def __init__(self, config: dict):
        self.config = config
        self.model_path = config.get("model_path", "./models/gfpgan")
        self._estimated_vram_mb = config.get("estimated_vram_mb", 2000)
        self.restorer = None

    @property
    def model_id(self) -> str:
        return "face-restorer"

    @property
    def estimated_vram_mb(self) -> int:
        return self._estimated_vram_mb

    def load(self, device="cuda"):
        # 🚀 [2026-04-05] Fix: 로컬 파일 체크
        import os
        if not os.path.exists(self.model_path):
            logger.warning(f"[PostProcessor] GFPGAN weights not found at {self.model_path}. Skipping face restoration.")
            self.restorer = None
            return

        if not torch or not cv2:
            logger.warning("[PostProcessor] PyTorch or OpenCV not installed. Mocking GFPGAN.")
            self.restorer = "dummy_gfpgan"
            return
            
        try:
            logger.info(f"[PostProcessor] Loading GFPGAN from {self.model_path}")
            # TODO: 실제 GFPGAN 인스턴스화
            # self.restorer = GFPGANer(
            #     model_path=self.model_path,
            #     upscale=1,
            #     arch='clean',
            #     channel_multiplier=2,
            #     bg_upsampler=None
            # )
            self.restorer = "dummy_gfpgan"
        except Exception as e:
            logger.error(f"[PostProcessor] Failed to load GFPGAN: {e}")
            raise

    def unload(self):
        self.restorer = None
        if torch and torch.cuda.is_available():
            gc.collect()
            torch.cuda.empty_cache()

    def is_loaded(self) -> bool:
        return self.restorer is not None

    def run(self, image: Image.Image, restore_strength: float = 0.5):
        if self.restorer == "dummy_gfpgan":
            return image
            
        try:
            # PIL -> OpenCV (BGR) 변환
            cv_img = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
            
            # TODO: GFPGAN 추론 (가짜 로직)
            # _, _, restored_img = self.restorer.enhance(
            #     cv_img,
            #     has_aligned=False,
            #     only_center_face=False,
            #     paste_back=True,
            #     weight=restore_strength
            # )
            restored_img = cv_img # 더미
            
            # OpenCV (BGR) -> PIL 변환
            result_img = Image.fromarray(cv2.cvtColor(restored_img, cv2.COLOR_BGR2RGB))
            return result_img
        except Exception as e:
            logger.error(f"[PostProcessor] GFPGAN enhancement error: {e}")
            raise


class PostProcessorStep(PipelineStep):
    name = "postprocessing"
    progress_range = (75, 90)
    
    def __init__(self):
        self.config = get_models_config().get("models", {}).get("face-restorer", {})

    def requires_gpu(self) -> bool:
        return True

    def get_required_models(self) -> list[str]:
        return ["face-restorer"]

    def execute(self, ctx: PipelineContext) -> PipelineContext:
        logger.info(f"[PostProcessorStep] Starting face restoration for job {ctx.job_id}")
        
        try:
            if ctx.result_image is None:
                raise ValueError("No result image found from previous inference step")
            
            strength = self.config.get("restore_strength", 0.5)
            
            if not ctx.registry:
                raise ValueError("ModelRegistry is not injected into PipelineContext")
                
            runner = ctx.registry.ensure_loaded("face-restorer")
            restored_img = runner.run(ctx.result_image, restore_strength=strength)
            
            ctx.postprocessed_image = restored_img
            
        except Exception as e:
            logger.exception(f"[PostProcessorStep] Face restoration failed: {e}")
            # 후처리 실패 시 파이프라인 전체를 죽이지 않고 원본 결과물이라도 반환 (Graceful Degradation)
            logger.warning(f"[PostProcessorStep] Graceful Degradation: Returning original inference result without face restoration")
            ctx.postprocessed_image = ctx.result_image
            ctx.errors.append({"step": self.name, "error": str(e), "note": "Post-processing skipped"})
            # recoverable=False 대신 예외를 던지지 않고 넘어감. (선택적 구현)
            
        logger.info(f"[PostProcessorStep] Postprocessing completed for job {ctx.job_id}")
        return ctx
