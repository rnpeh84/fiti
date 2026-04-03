"""
[용도]
입력 이미지 검증 단계(InputValidatorStep)의 기능을 테스트하는 단위 테스트 파일.

[기능]
- 올바른 이미지, 저해상도 이미지, 손상된 이미지를 가상으로 생성하여 Fail-Fast 검증 로직이 제대로 예외(PipelineStepError)를 던지는지 확인합니다.
"""

import pytest
from unittest.mock import patch, MagicMock
from PIL import Image, UnidentifiedImageError
from engine.interfaces import PipelineContext, ValidationLevel, PipelineStepError
from engine.steps.input_validator import InputValidatorStep

@pytest.fixture
def mock_config():
    return {
        "person_image": {"min_resolution": [256, 256], "max_resolution": [2048, 2048]},
        "garment_image": {"min_resolution": [128, 128], "max_resolution": [2048, 2048]}
    }

def test_input_validator_passes_valid_images(mock_config):
    with patch("engine.steps.input_validator.get_validation_config", return_value=mock_config):
        validator = InputValidatorStep()
        
        ctx = PipelineContext(job_id="test1", person_image_path="valid_p.jpg", garment_image_path="valid_g.jpg")
        
        # PIL.Image.open 동작 Mocking (정상 이미지 모사)
        mock_img = MagicMock()
        mock_img.size = (512, 512)
        mock_img.verify = MagicMock()
        
        with patch("PIL.Image.open", return_value=MagicMock(__enter__=lambda _: mock_img, __exit__=lambda *args: None)):
            result_ctx = validator.execute(ctx)
            
        assert result_ctx.validation_result["level"] == ValidationLevel.PASS.value
        assert "OK" in result_ctx.validation_result["checks"]["person"]["reason"]

def test_input_validator_rejects_low_resolution(mock_config):
    with patch("engine.steps.input_validator.get_validation_config", return_value=mock_config):
        validator = InputValidatorStep()
        ctx = PipelineContext(job_id="test2", person_image_path="low_p.jpg", garment_image_path="low_g.jpg")
        
        # 저해상도 이미지 모사
        mock_img = MagicMock()
        mock_img.size = (100, 100) # 설정된 256, 256 보다 작음
        
        with patch("PIL.Image.open", return_value=MagicMock(__enter__=lambda _: mock_img, __exit__=lambda *args: None)):
            with pytest.raises(PipelineStepError) as exc_info:
                validator.execute(ctx)
                
            assert not exc_info.value.recoverable  # 재시도 불가여야 함
            assert "해상도가 너무 낮습니다" in exc_info.value.message

def test_input_validator_rejects_corrupted_image(mock_config):
    with patch("engine.steps.input_validator.get_validation_config", return_value=mock_config):
        validator = InputValidatorStep()
        ctx = PipelineContext(job_id="test3", person_image_path="corrupt.jpg", garment_image_path="valid_g.jpg")
        
        # 파일 손상 에러 모사
        with patch("PIL.Image.open", side_effect=UnidentifiedImageError("cannot identify image file")):
            with pytest.raises(PipelineStepError) as exc_info:
                validator.execute(ctx)
                
            assert "형식이거나 파일이 손상" in exc_info.value.message
