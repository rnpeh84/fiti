"""
[용도]
AI 추론 전 인체와 의류를 정밀하게 분석(마스킹)하는 전처리 파이프라인.

[기능]
- DensePose: 인물 이미지에서 인체 부위(파트)별 분할 맵(Segmentation map)을 추출합니다.
- SAM 2: 픽셀 수준의 초정밀 마스크를 생성하여 합성 시 경계를 자연스럽게 만듭니다.
- 공통 헬퍼 클래스를 활용하여 모델 로드 및 추론 에러를 관리합니다.
"""

import logging
import numpy as np
from PIL import Image

try:
    import torch
except ImportError:
    torch = None

from engine.interfaces import PipelineStep, PipelineContext, PipelineStepError, ModelRunner

logger = logging.getLogger("engine.preprocessor")

class DensePoseModel(ModelRunner):
    """DensePose 모델 러너 (Detectron2 기반)"""
    model_id = "densepose"
    estimated_vram_mb = 2000

    def __init__(self, config: dict):
        self.model_path = config.get("model_path", "./models/densepose")
        self.predictor = None

    def load(self, device="cuda"):
        # 🚀 [2026-04-05] Fix: 로컬 파일 체크
        import os
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"[DensePose] Weights not found at {self.model_path}. Run './script/download_weights.sh'")

        # TODO: Detectron2 설정 및 모델 로드 로직 구현
        # cfg = setup_detectron2_config(self.model_path)
        # self.predictor = DefaultPredictor(cfg)
        logger.debug("[DensePose] Model loaded successfully (Dummy load).")
        self.predictor = "dummy_predictor"

    def unload(self):
        self.predictor = None

    def is_loaded(self) -> bool:
        return self.predictor is not None

    def run(self, image_path: str):
        # TODO: 실제 Detectron2 추론 로직 적용
        # img = read_image(image_path, format="BGR")
        # outputs = self.predictor(img)
        # return outputs["instances"]...
        return np.zeros((1024, 1024), dtype=np.uint8)


class SAM2Model(ModelRunner):
    """SAM 2 모델 러너"""

    def __init__(self, config: dict):
        self.config = config
        self.model_path = config.get("model_path", "./models/sam2")
        self._estimated_vram_mb = config.get("estimated_vram_mb", 3000)
        self.model = None

    @property
    def model_id(self) -> str:
        return "sam2"

    @property
    def estimated_vram_mb(self) -> int:
        return self._estimated_vram_mb

    def load(self, device="cuda"):
        # TODO: SAM2 로드 로직 구현
        # from sam2.build_sam import build_sam2
        # self.model = build_sam2(...)
        logger.debug("[SAM2] Model loaded successfully (Dummy load).")
        self.model = "dummy_sam2"

    def unload(self):
        self.model = None

    def is_loaded(self) -> bool:
        return self.model is not None

    def run(self, image_path: str, prompt_mask: np.ndarray):
        # TODO: 실제 SAM 2 추론 로직 적용
        return np.zeros((1024, 1024), dtype=np.uint8)


class PreProcessorStep(PipelineStep):
    """DensePose와 SAM 2를 이용해 VTON에 필요한 마스크와 포즈 맵을 추출하는 단계"""
    name = "preprocessing"
    progress_range = (10, 35)

    def requires_gpu(self) -> bool:
        return True

    def get_required_models(self) -> list[str]:
        return ["densepose", "sam2"]

    def execute(self, ctx: PipelineContext) -> PipelineContext:
        logger.info(f"[PreProcessor] Start preprocessing for job {ctx.job_id}")

        try:
            # 1. 의류 부위에 따른 마스킹 설정 가져오기 (GarmentRouter 등에서 설정된 값)
            mask_config = ctx.mask_config or {"segments": [1, 2], "preserve": ["hands", "face"]}
            
            # 2. 모델 레지스트리에서 모델 가져오기
            if not ctx.registry:
                raise ValueError("ModelRegistry is not injected into PipelineContext")
            
            logger.info(f"[PreProcessor] Extracting DensePose map...")
            densepose = ctx.registry.ensure_loaded("densepose")
            ctx.densepose_map = densepose.run(ctx.person_image_path)
            
            logger.info(f"[PreProcessor] Extracting high-res mask using SAM 2...")
            sam2 = ctx.registry.ensure_loaded("sam2")
            ctx.segmentation_mask = sam2.run(ctx.person_image_path, ctx.densepose_map)

        except Exception as e:
            logger.exception(f"[PreProcessor] Preprocessing failed: {e}")
            # 모델 추론 에러는 OOM 등 일시적 문제일 수 있으므로 recoverable=True 지정 가능
            raise PipelineStepError(
                self.name, 
                f"전처리 실패 (DensePose/SAM2): {str(e)}", 
                recoverable=True
            )

        logger.info(f"[PreProcessor] Preprocessing completed for job {ctx.job_id}")
        return ctx
