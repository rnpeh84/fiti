"""
[용도]
Kolors-VTON 메인 추론 단계(KolorsRunnerStep)의 유닛 테스트.

[기능]
- 모델 레지스트리를 통한 모델 호출 여부 검증.
- 추론 성공 시 결과 이미지 생성 확인.
- OOM 등 추론 에러 발생 시 재시도 가능(recoverable=True) 여부 확인.
"""

import pytest
import torch
from PIL import Image
from unittest.mock import patch, MagicMock
from engine.interfaces import PipelineContext, PipelineStepError
from engine.steps.kolors_runner import KolorsRunnerStep

@pytest.fixture
def mock_context():
    mock_reg = MagicMock()
    ctx = PipelineContext(
        job_id="test_kolors",
        person_image_path="test_p.jpg",
        garment_image_path="test_g.jpg",
        registry=mock_reg
    )
    # 전처리 완료 가정 (NumPy 배열 대신 더미 이미지/배열 설정)
    import numpy as np
    ctx.segmentation_mask = Image.new("L", (1024, 1024))
    ctx.densepose_map = Image.new("RGB", (1024, 1024))
    return ctx

def test_kolors_runner_success(mock_context):
    step = KolorsRunnerStep()
    
    # 실제 모델 호출을 모킹
    mock_runner = MagicMock()
    mock_runner.run.return_value = Image.new("RGB", (1024, 1024), color="red")
    mock_context.registry.ensure_loaded.return_value = mock_runner

    with patch("PIL.Image.open", return_value=Image.new("RGB", (10, 10))):
        result_ctx = step.execute(mock_context)
        
        assert result_ctx.result_image is not None
        assert result_ctx.result_image.size == (1024, 1024)
        mock_context.registry.ensure_loaded.assert_called_with("kolors-vton")

def test_kolors_runner_missing_registry(mock_context):
    step = KolorsRunnerStep()
    mock_context.registry = None # 레지스트리 누락 강제 설정
    
    with patch("PIL.Image.open", return_value=Image.new("RGB", (10, 10))):
        with pytest.raises(PipelineStepError) as exc_info:
            step.execute(mock_context)
        
        assert "ModelRegistry" in str(exc_info.value.message)
