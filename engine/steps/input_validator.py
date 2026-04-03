"""
[용도]
사용자가 업로드한 이미지가 피팅(Try-On)에 적합한지 파이프라인의 최선두에서 검증(Validation)하는 단계.

[기능]
- 해상도, 파일 손상 여부 등을 검증합니다.
- 불량 데이터로 인한 무의미한 GPU 메모리 점유와 시간 낭비를 사전에 차단(Fail-Fast).
- 통과하지 못한 경우 `ValidationLevel.REJECT`를 반환하여 즉시 파이프라인을 중지시킵니다.
"""

import logging
from PIL import Image, UnidentifiedImageError
from engine.interfaces import PipelineStep, PipelineContext, ValidationLevel, PipelineStepError
from engine.config_loader import get_validation_config

logger = logging.getLogger("engine.validator")

class InputValidatorStep(PipelineStep):
    name = "input_validation"
    progress_range = (0, 10)

    def __init__(self):
        self.config = get_validation_config()
        self.person_cfg = self.config.get("person_image", {})
        self.garment_cfg = self.config.get("garment_image", {})

    def execute(self, ctx: PipelineContext) -> PipelineContext:
        logger.info(f"[Validator] Start validating inputs for job {ctx.job_id}")
        
        checks = {}
        messages = []
        overall_level = ValidationLevel.PASS

        # 1. 인물 이미지 검증
        person_res = self._check_image_validity(ctx.person_image_path, self.person_cfg)
        checks["person"] = person_res
        if person_res["level"] == ValidationLevel.REJECT:
            messages.append(f"Person Image: {person_res['reason']}")
            overall_level = ValidationLevel.REJECT

        # 2. 의류 이미지 검증
        garment_res = self._check_image_validity(ctx.garment_image_path, self.garment_cfg)
        checks["garment"] = garment_res
        if garment_res["level"] == ValidationLevel.REJECT:
            messages.append(f"Garment Image: {garment_res['reason']}")
            overall_level = ValidationLevel.REJECT

        # 결과 저장
        ctx.validation_result = {
            "level": overall_level.value,
            "checks": checks,
            "messages": messages
        }

        # Fail-Fast: REJECT 시 파이프라인 중단
        if overall_level == ValidationLevel.REJECT:
            logger.error(f"[Validator] Validation rejected for job {ctx.job_id}: {messages}")
            # 입력 오류는 재시도해도 의미가 없으므로 recoverable=False
            raise PipelineStepError(
                self.name,
                f"입력 이미지 검증 실패: {'; '.join(messages)}",
                recoverable=False
            )

        logger.info(f"[Validator] Validation passed for job {ctx.job_id}")
        return ctx

    def _check_image_validity(self, path: str, cfg: dict) -> dict:
        """단일 이미지 파일의 손상 여부 및 기본 해상도를 검사합니다."""
        try:
            with Image.open(path) as img:
                img.verify() # 파일 손상 여부 확인
            
            # 다시 열어서 해상도 체크
            with Image.open(path) as img:
                width, height = img.size
                
                min_w, min_h = cfg.get("min_resolution", [256, 256])
                max_w, max_h = cfg.get("max_resolution", [4096, 4096])

                if width < min_w or height < min_h:
                    return {"level": ValidationLevel.REJECT, "reason": f"해상도가 너무 낮습니다. ({width}x{height})"}
                if width > max_w or height > max_h:
                    # 너무 크면 에러 대신 경고(Warning) 후 내부에서 리사이즈 처리할 수 있도록 함
                    return {"level": ValidationLevel.WARNING, "reason": f"해상도가 너무 높습니다. ({width}x{height})"}

                return {"level": ValidationLevel.PASS, "reason": "OK"}

        except FileNotFoundError:
            return {"level": ValidationLevel.REJECT, "reason": "파일을 찾을 수 없습니다."}
        except UnidentifiedImageError:
            return {"level": ValidationLevel.REJECT, "reason": "지원하지 않는 이미지 형식이거나 파일이 손상되었습니다."}
        except Exception as e:
            logger.error(f"[Validator] Unexpected error validating {path}: {e}")
            return {"level": ValidationLevel.REJECT, "reason": "알 수 없는 이미지 검증 오류가 발생했습니다."}
