"""
[용도]
Phase 1 기능 검증을 위한 더미 파이프라인 E2E 테스트.

[기능]
- Orchestrator가 DummyInferenceStep을 정상적으로 실행하고 Context에 결과를 반영하는지 확인.
- (향후 API 및 실제 Worker 연동 E2E 테스트 뼈대 역할)
"""

import pytest
import asyncio
from pathlib import Path
from unittest.mock import patch, AsyncMock
from engine.interfaces import PipelineContext
from engine.orchestrator import PipelineOrchestrator
from engine.registry import ModelRegistry
from engine.steps.dummy_step import DummyInferenceStep

@pytest.mark.asyncio
async def test_dummy_pipeline_orchestration():
    # 1. 뼈대 설정
    registry = ModelRegistry()
    mock_callback = AsyncMock()
    orchestrator = PipelineOrchestrator(registry=registry, progress_callback=mock_callback)
    orchestrator.add_step(DummyInferenceStep())

    ctx = PipelineContext(
        job_id="test_e2e_job",
        person_image_path="test_person.jpg",
        garment_image_path="test_garment.jpg",
    )

    # 2. 실행 (실제 파일 복사(shutil.copy)는 Mocking하여 에러 방지)
    with patch("shutil.copy", return_value=None):
        with patch("pathlib.Path.mkdir", return_value=None):
            result_ctx = await orchestrator.run(ctx)

    # 3. 검증
    assert result_ctx.job_id == "test_e2e_job"
    assert result_ctx.qa_passed is True
    assert "dummy_metric" in result_ctx.qa_scores
    
    # 콜백(Progress 이벤트)이 2번 이상 호출되었는지 확인 (시작: 0%, 완료: 100%)
    assert mock_callback.call_count >= 2
