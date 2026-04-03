"""
[용도]
가상 피팅(Try-On) 요청 및 응답에 사용되는 Pydantic 스키마 정의.

[기능]
- API 요청(입력)과 응답(출력)의 데이터 구조 및 타입을 엄격하게 검증합니다.
"""

from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class TryOnCreateResponse(BaseModel):
    """피팅 작업 생성(POST /tryon) 응답 스키마"""
    job_id: str
    status: str = "queued"
    stream_url: str

class TryOnStatusResponse(BaseModel):
    """작업 상태 조회 응답 스키마"""
    job_id: str
    status: str
    created_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None

class TryOnResultResponse(BaseModel):
    """완료된 작업 결과 조회 응답 스키마"""
    job_id: str
    result_url: str
    qa_scores: Optional[dict] = None
    completed_at: Optional[float] = None
    inference_time_ms: Optional[int] = None
