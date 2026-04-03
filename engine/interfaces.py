"""
[용도]
AI 추론 파이프라인의 핵심 인터페이스(ABC)와 데이터 구조를 정의합니다.

[기능]
- `PipelineContext`: 파이프라인 내 단계(Step) 간 데이터를 전달하는 컨텍스트 객체.
- `PipelineStep`: 각 전처리/추론/후처리 단계가 상속받아야 할 기본 구조.
- `ModelRunner`: GPU 모델 로드/언로드를 일관되게 관리하기 위한 구조.
- `QualityMetric`: 추론 품질 검증 지표 구조.

이 파일은 Interface First 원칙에 따라, 파이프라인의 명확한 책임을 분리합니다.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class GarmentType(Enum):
    TOP = "top"
    BOTTOM = "bottom"
    DRESS = "dress"
    OUTER = "outer"


class ValidationLevel(Enum):
    PASS = "pass"
    WARNING = "warning"
    REJECT = "reject"


@dataclass
class PipelineContext:
    """파이프라인 전체에서 공유되는 상태 정보 객체."""
    job_id: str
    person_image_path: str
    garment_image_path: str

    garment_type: Optional[GarmentType] = None
    garment_type_override: Optional[str] = None

    validation_result: Optional[dict] = None
    densepose_map: Optional[Any] = None
    segmentation_mask: Optional[Any] = None
    mask_config: Optional[dict] = None

    prompt_positive: Optional[str] = None
    prompt_negative: Optional[str] = None

    result_image: Optional[Any] = None
    postprocessed_image: Optional[Any] = None
    final_image_path: Optional[str] = None

    qa_scores: Optional[dict] = None
    qa_passed: bool = False
    retry_count: int = 0

    registry: Optional[Any] = None # 🚨 QA 4차 지적 해결: 컨텍스트를 통한 모델 레지스트리 의존성 주입

    inference_params: dict = field(default_factory=dict)
    timing: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)


class PipelineStep(ABC):
    """각 파이프라인 단계(Step)의 추상 클래스."""

    @property
    @abstractmethod
    def name(self) -> str:
        """단계의 고유 이름"""
        ...

    @property
    @abstractmethod
    def progress_range(self) -> tuple[int, int]:
        """이 단계가 처리하는 전체 진행률의 범위 (시작%, 종료%)"""
        ...

    @abstractmethod
    def execute(self, ctx: PipelineContext) -> PipelineContext:
        """단계를 실행하고 변경된 컨텍스트를 반환합니다."""
        ...

    def requires_gpu(self) -> bool:
        """이 단계가 GPU 연산을 요구하는지 여부"""
        return False

    def get_required_models(self) -> list[str]:
        """이 단계 실행에 필요한 모델 ID 목록 (ModelRegistry용)"""
        return []


class ModelRunner(ABC):
    """GPU에 로드되는 AI 모델을 추상화한 클래스."""

    @property
    @abstractmethod
    def model_id(self) -> str:
        """모델의 고유 식별자 (예: 'kolors-vton')"""
        ...

    @property
    @abstractmethod
    def estimated_vram_mb(self) -> int:
        """추정되는 GPU VRAM 사용량 (MB). 로드 관리용."""
        ...

    @abstractmethod
    def load(self, device: str = "cuda") -> None:
        """모델을 GPU 메모리에 로드합니다."""
        ...

    @abstractmethod
    def unload(self) -> None:
        """모델을 GPU 메모리에서 해제하고 캐시를 비웁니다."""
        ...

    @abstractmethod
    def is_loaded(self) -> bool:
        """모델이 현재 로드되어 있는지 여부를 반환합니다."""
        ...

    @abstractmethod
    def run(self, *args, **kwargs) -> Any:
        """실제 추론을 실행합니다."""
        ...


class PipelineStepError(Exception):
    """파이프라인 단계 실행 중 발생하는 예외 구조."""
    def __init__(self, step_name: str, message: str, recoverable: bool = False):
        self.step_name = step_name
        self.message = message
        self.recoverable = recoverable
        super().__init__(f"[{step_name}] {message}")


class QualityMetric(ABC):
    """결과 이미지 품질을 평가하는 메트릭 구조."""

    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @abstractmethod
    def compute(self, original, generated) -> float:
        ...

    @abstractmethod
    def threshold(self) -> float:
        ...

    def passed(self, original, generated) -> bool:
        return self.compute(original, generated) >= self.threshold()
