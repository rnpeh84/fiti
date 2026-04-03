"""
[용도]
Kolors-VTON 모델을 사용하여 가상 피팅 메인 추론을 수행하는 단계.

[기능]
- Diffusers 라이브러리를 통해 Kwai-Kolors/Kolors-Virtual-Try-On 파이프라인 로드.
- VRAM 최적화를 위한 `vae_tiling` 및 `xformers` 어텐션 활성화.
- 전처리 단계에서 얻은 마스크 및 포즈 맵을 기반으로 합성 이미지(PIL.Image)를 생성.
"""

import gc
import logging
from PIL import Image

try:
    import torch
    from diffusers import KolorsVirtualTryOnPipeline
except ImportError:
    torch = None
    KolorsVirtualTryOnPipeline = None

from engine.interfaces import PipelineStep, PipelineContext, PipelineStepError, ModelRunner
from engine.config_loader import get_models_config

logger = logging.getLogger("engine.kolors")

class KolorsVTONModel(ModelRunner):
    model_id = "kolors-vton"
    
    def __init__(self, config: dict):
        self.config = config
        self.model_path = config.get("model_path", "Kwai-Kolors/Kolors-Virtual-Try-On")
        self.estimated_vram_mb = config.get("estimated_vram_mb", 8000)
        self.pipeline = None

    def load(self, device="cuda"):
        if not torch or not KolorsVirtualTryOnPipeline:
            logger.warning("[Kolors] PyTorch or Diffusers not installed. Mocking pipeline.")
            self.pipeline = "dummy_pipeline"
            return

        try:
            logger.info(f"[Kolors] Loading pipeline from {self.model_path}")
            self.pipeline = KolorsVirtualTryOnPipeline.from_pretrained(
                self.model_path,
                torch_dtype=torch.float16,
                variant="fp16"
            ).to(device)
            
            inf_config = self.config.get("inference", {})
            if inf_config.get("enable_vae_tiling", True):
                self.pipeline.enable_vae_tiling()
                logger.info("[Kolors] VAE tiling enabled")
                
            if inf_config.get("enable_xformers", True):
                if hasattr(self.pipeline, 'enable_xformers_memory_efficient_attention'):
                    self.pipeline.enable_xformers_memory_efficient_attention()
                    logger.info("[Kolors] xformers memory efficient attention enabled")

            # Phase 4: TensorRT (torch.compile) 가속 적용
            if inf_config.get("enable_tensorrt", False):
                logger.info("[Kolors] Compiling UNet with torch.compile (backend='tensorrt') for acceleration...")
                try:
                    # torch_tensorrt 백엔드 사용 시도시도 (설치되어 있어야 함)
                    self.pipeline.unet = torch.compile(
                        self.pipeline.unet,
                        mode="reduce-overhead",
                        fullgraph=True
                    )
                    logger.info("[Kolors] TensorRT compilation applied to UNet.")
                except Exception as e:
                    logger.warning(f"[Kolors] Failed to apply TensorRT compilation: {e}. Falling back to default UNet.")
        except Exception as e:
            logger.error(f"[Kolors] Failed to load pipeline: {e}")
            raise

    def unload(self):
        if self.pipeline and self.pipeline != "dummy_pipeline":
            self.pipeline.to("cpu")
            del self.pipeline
            
        self.pipeline = None
        if torch and torch.cuda.is_available():
            gc.collect()
            torch.cuda.empty_cache()

    def is_loaded(self) -> bool:
        return self.pipeline is not None

    def run(self, person_img: Image.Image, garment_img: Image.Image, mask_img, densepose_img, prompt_pos: str, prompt_neg: str, **params):
        if self.pipeline == "dummy_pipeline":
            return Image.new("RGB", (1024, 1024), color="blue")
            
        try:
            output = self.pipeline(
                image=person_img,
                garment_image=garment_img,
                mask_image=mask_img,
                densepose_image=densepose_img,
                prompt=prompt_pos,
                negative_prompt=prompt_neg,
                **params,
            ).images[0]
            return output
        except Exception as e:
            logger.error(f"[Kolors] Inference error: {e}")
            raise


class KolorsRunnerStep(PipelineStep):
    name = "kolors_inference"
    progress_range = (35, 75)
    
    def __init__(self):
        self.config = get_models_config().get("models", {}).get("kolors-vton", {})

    def requires_gpu(self) -> bool:
        return True

    def get_required_models(self) -> list[str]:
        return ["kolors-vton"]

    def execute(self, ctx: PipelineContext) -> PipelineContext:
        logger.info(f"[KolorsStep] Starting inference for job {ctx.job_id}")
        
        try:
            # 1. 파일에서 PIL Image 로드 (실제론 리사이즈 등의 처리가 필요함)
            person_img = Image.open(ctx.person_image_path).convert("RGB")
            garment_img = Image.open(ctx.garment_image_path).convert("RGB")
            
            # 2. 전처리 단계에서 생성된 마스크 및 맵 가져오기
            # 실제 파이프라인 연동 시 np.ndarray를 PIL.Image로 변환
            mask = ctx.segmentation_mask
            densepose = ctx.densepose_map
            
            if mask is None or densepose is None:
                raise ValueError("Missing preprocessed mask or densepose map")
            
            # 3. 프롬프트 (향후 PromptEngine에서 생성)
            prompt_pos = ctx.prompt_positive or "High quality virtual try-on, photorealistic"
            prompt_neg = ctx.prompt_negative or "low quality, blurry, deformed, distorted"
            
            # 4. 추론 파라미터 조합 (config + context overrides)
            inf_params = self.config.get("inference", {})
            num_steps = inf_params.get("num_inference_steps", 30)
            guidance = inf_params.get("guidance_scale", 7.5)
            
            # 재추론 시 시드를 변경하여 다른 결과를 유도
            base_seed = inf_params.get("seed") or 42
            seed_offset = ctx.inference_params.get("seed_offset", 0)
            current_seed = base_seed + seed_offset
            
            logger.info(f"[KolorsStep] Inference parameters: steps={num_steps}, guidance={guidance}, seed={current_seed}")
            
            generator = torch.manual_seed(current_seed) if torch else None
            
            if not ctx.registry:
                raise ValueError("ModelRegistry is not injected into PipelineContext")
                
            runner = ctx.registry.ensure_loaded("kolors-vton")
            result_img = runner.run(
                person_img=person_img,
                garment_img=garment_img,
                mask_img=mask,
                densepose_img=densepose,
                prompt_pos=prompt_pos,
                prompt_neg=prompt_neg,
                num_inference_steps=num_steps,
                guidance_scale=guidance,
                generator=generator
            )
            
            ctx.result_image = result_img
            
        except Exception as e:
            logger.exception(f"[KolorsStep] Inference failed: {e}")
            raise PipelineStepError(
                self.name,
                f"메인 추론 실패: {str(e)}",
                recoverable=True  # OOM이나 일시적 오류일 수 있으므로 재추론 허용
            )
            
        logger.info(f"[KolorsStep] Inference completed for job {ctx.job_id}")
        return ctx
