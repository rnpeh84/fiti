"""
[용도]
PostProcessorStep 단위 테스트.

[기능]
- 후처리 중 예외가 발생하더라도 서비스 중단 없이 원본 추론 이미지를 그대로 반환(Graceful Degradation)하는지 검증.
"""

import pytest
from unittest.mock import patch, MagicMock
from PIL import Image
from engine.interfaces import PipelineContext
from engine.steps.postprocessor import PostProcessorStep

def test_postprocessor_graceful_degradation():
    step = PostProcessorStep()
    ctx = PipelineContext(job_id="test_post", person_image_path="p.jpg", garment_image_path="g.jpg")
    
    # 이전 단계(Kolors)에서 넘어온 이미지
    dummy_result = Image.new("RGB", (100, 100), color="blue")
    ctx.result_image = dummy_result
    
    # 후처리 중 의도적 에러 발생 (예: 모델 로드 실패)
    with patch("engine.config_loader.get_models_config", side_effect=RuntimeError("Face restorer error")):
        result_ctx = step.execute(ctx)
        
        # 에러가 던져지지 않고 삼켜져야 함 (Graceful Degradation)
        # 결과 이미지는 원본(dummy_result) 그대로 유지되어야 함
        assert result_ctx.postprocessed_image == dummy_result
        assert len(result_ctx.errors) > 0
        assert "Post-processing skipped" in result_ctx.errors[0]["note"]
