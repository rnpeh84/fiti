"""
[용도]
전처리 파이프라인(PreProcessorStep)의 기능 및 예외 처리를 테스트하는 단위 테스트 파일.

[기능]
- DensePose와 SAM2 모델이 정상적으로 로드되었다고 가정할 때, 실행 흐름을 테스트.
- 추론 중 모델 오류 발생 시, Graceful Degradation(recoverable=True)으로 예외를 던지는지 검증.
"""

import pytest
import numpy as np
from unittest.mock import patch, MagicMock
from engine.interfaces import PipelineContext, PipelineStepError
from engine.steps.preprocessor import PreProcessorStep

def test_preprocessor_success_flow():
    step = PreProcessorStep()
    mock_registry = MagicMock()
    
    # Mock 모델의 run 결과가 NumPy 배열을 반환하도록 설정
    mock_model = MagicMock()
    mock_model.run.return_value = np.zeros((1024, 1024))
    mock_registry.ensure_loaded.return_value = mock_model
    
    ctx = PipelineContext(
        job_id="test_prep_1", 
        person_image_path="p.jpg", 
        garment_image_path="g.jpg", 
        registry=mock_registry
    )
    
    result_ctx = step.execute(ctx)
    
    # DensePose 맵과 SAM2 마스크가 NumPy 배열로 채워졌는지 검증
    assert isinstance(result_ctx.densepose_map, np.ndarray)
    assert isinstance(result_ctx.segmentation_mask, np.ndarray)
    assert result_ctx.densepose_map.shape == (1024, 1024)

def test_preprocessor_handles_model_error():
    step = PreProcessorStep()
    mock_registry = MagicMock()
    
    # ensure_loaded 실행 시 에러 발생 유도
    mock_registry.ensure_loaded.side_effect = RuntimeError("CUDA out of memory")
    
    ctx = PipelineContext(
        job_id="test_prep_2", 
        person_image_path="p.jpg", 
        garment_image_path="g.jpg", 
        registry=mock_registry
    )

    with pytest.raises(PipelineStepError) as exc_info:
        step.execute(ctx)

    # OOM 등은 재추론 가능하므로 recoverable=True 확인
    assert exc_info.value.recoverable is True
    assert "CUDA out of memory" in str(exc_info.value.message)
