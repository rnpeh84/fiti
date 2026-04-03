# spec/01 — AI 추론 엔진 파이프라인 상세 설계

> 이 문서는 `engine/` 디렉토리 전체의 설계를 정의합니다.
> 파이프라인 인터페이스, ModelRegistry, Worker 생명주기, 각 Step의 상세 구현 명세를 포함합니다.

---

## 1. 설계 목표

| 목표 | 구현 방법 |
| :--- | :--- |
| 단계별 독립성 | 각 Step을 ABC로 정의, 교체·추가가 자유로움 |
| VRAM 안전성 | ModelRegistry가 모델 로드/해제를 중앙 관리 |
| 관측 가능성 | 각 Step 완료 시 progress 이벤트 + MLflow 로깅 |
| 재추론 지원 | QA 실패 시 시드 변경 후 자동 재추론 (최대 2회) |
| 확장 용이 | 새 모델(예: 다른 VTON 엔진) 추가 시 Step 하나만 구현 |

---

## 2. 핵심 인터페이스 정의 — `engine/interfaces.py`

모든 파이프라인 Step은 아래 인터페이스를 구현합니다.

```python
# engine/interfaces.py
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional
from pathlib import Path


# ─── 공통 데이터 구조 ───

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
    """파이프라인 전체에서 공유되는 컨텍스트 객체.
    각 Step이 결과를 여기에 기록하고, 다음 Step이 읽습니다."""

    job_id: str
    person_image_path: str
    garment_image_path: str

    # Step 결과 (각 Step이 채움)
    garment_type: Optional[GarmentType] = None
    garment_type_override: Optional[str] = None   # 사용자가 직접 지정한 경우

    validation_result: Optional[dict] = None       # InputValidator 결과
    densepose_map: Optional[Any] = None            # numpy array
    segmentation_mask: Optional[Any] = None        # numpy array
    mask_config: Optional[dict] = None             # 카테고리별 마스킹 설정

    prompt_positive: Optional[str] = None
    prompt_negative: Optional[str] = None

    result_image: Optional[Any] = None             # PIL.Image 또는 numpy
    postprocessed_image: Optional[Any] = None
    final_image_path: Optional[str] = None

    qa_scores: Optional[dict] = None
    qa_passed: bool = False
    retry_count: int = 0

    # 메타 정보
    inference_params: dict = field(default_factory=dict)
    timing: dict = field(default_factory=dict)     # {step_name: elapsed_ms}
    errors: list = field(default_factory=list)


# ─── Step 인터페이스 ───

class PipelineStep(ABC):
    """모든 파이프라인 Step의 기본 인터페이스"""

    @property
    @abstractmethod
    def name(self) -> str:
        """Step 이름 (progress 이벤트 및 로깅에 사용)"""
        ...

    @property
    @abstractmethod
    def progress_range(self) -> tuple[int, int]:
        """이 Step이 담당하는 진행률 범위 (start_pct, end_pct)"""
        ...

    @abstractmethod
    def execute(self, ctx: PipelineContext) -> PipelineContext:
        """Step 실행. ctx를 수정하여 반환합니다.
        실패 시 PipelineStepError를 raise합니다."""
        ...

    def requires_gpu(self) -> bool:
        """이 Step이 GPU를 필요로 하는지 여부. 기본: False"""
        return False

    def get_required_models(self) -> list[str]:
        """이 Step이 필요로 하는 모델 ID 목록. ModelRegistry가 사전 로드에 사용."""
        return []


# ─── 모델 인터페이스 ───

class ModelRunner(ABC):
    """GPU 모델의 로드/추론/해제를 추상화"""

    @property
    @abstractmethod
    def model_id(self) -> str:
        """모델 고유 식별자 (예: 'kolors-vton', 'densepose', 'sam2')"""
        ...

    @property
    @abstractmethod
    def estimated_vram_mb(self) -> int:
        """추정 VRAM 사용량 (MB). ModelRegistry의 로드 판단에 사용."""
        ...

    @abstractmethod
    def load(self, device: str = "cuda") -> None:
        """모델을 VRAM에 로드"""
        ...

    @abstractmethod
    def unload(self) -> None:
        """모델을 VRAM에서 해제 (del + empty_cache)"""
        ...

    @abstractmethod
    def is_loaded(self) -> bool:
        ...

    @abstractmethod
    def run(self, *args, **kwargs) -> Any:
        """추론 실행"""
        ...


# ─── 에러 ───

class PipelineStepError(Exception):
    """Step 실행 중 발생하는 에러"""
    def __init__(self, step_name: str, message: str, recoverable: bool = False):
        self.step_name = step_name
        self.message = message
        self.recoverable = recoverable
        super().__init__(f"[{step_name}] {message}")


class QualityMetric(ABC):
    """품질 평가 메트릭 인터페이스"""

    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @abstractmethod
    def compute(self, original, generated) -> float:
        ...

    @abstractmethod
    def threshold(self) -> float:
        """통과 임계값"""
        ...

    def passed(self, original, generated) -> bool:
        score = self.compute(original, generated)
        return score >= self.threshold()  # LPIPS는 override하여 <=로 변경
```

---

## 3. ModelRegistry — `engine/registry.py`

단일 GPU 환경에서 여러 모델을 안전하게 관리하는 **중앙 관리자**입니다.

### 3.1 설계 의도

- 전처리 모델(DensePose, SAM2)과 추론 모델(Kolors-VTON)은 동시에 VRAM에 올리면 OOM.
- ModelRegistry가 현재 로드된 모델을 추적하고, 새 모델이 필요하면 기존 모델을 해제한 뒤 로드.
- **LRU 방식**: 가장 오래 사용하지 않은 모델부터 해제.

### 3.2 구현 명세

```python
# engine/registry.py
import gc
import time
import torch
from typing import Optional
from engine.interfaces import ModelRunner

class ModelRegistry:
    """GPU 모델 중앙 관리자. 단일 GPU 환경의 VRAM을 안전하게 관리합니다."""

    def __init__(self, max_vram_mb: int = 12000, device: str = "cuda"):
        self.max_vram_mb = max_vram_mb
        self.device = device
        self._runners: dict[str, ModelRunner] = {}       # 등록된 전체 Runner
        self._loaded: dict[str, float] = {}               # model_id → 마지막 사용 시각
        self._current_vram_mb: int = 0

    def register(self, runner: ModelRunner) -> None:
        """모델 Runner를 레지스트리에 등록 (로드하지는 않음)"""
        self._runners[runner.model_id] = runner

    def ensure_loaded(self, model_id: str) -> ModelRunner:
        """모델이 VRAM에 로드되어 있는지 확인하고, 없으면 로드합니다.
        VRAM이 부족하면 LRU 모델을 해제합니다."""
        runner = self._runners.get(model_id)
        if runner is None:
            raise ValueError(f"Model '{model_id}' is not registered")

        if runner.is_loaded():
            self._loaded[model_id] = time.time()
            return runner

        # VRAM 공간 확보
        needed = runner.estimated_vram_mb
        while self._current_vram_mb + needed > self.max_vram_mb and self._loaded:
            self._evict_lru()

        # 로드
        runner.load(self.device)
        self._loaded[model_id] = time.time()
        self._current_vram_mb += runner.estimated_vram_mb
        return runner

    def release(self, model_id: str) -> None:
        """특정 모델을 명시적으로 해제"""
        runner = self._runners.get(model_id)
        if runner and runner.is_loaded():
            runner.unload()
            self._current_vram_mb -= runner.estimated_vram_mb
            self._loaded.pop(model_id, None)
            gc.collect()
            torch.cuda.empty_cache()

    def release_all(self) -> None:
        """모든 모델 해제"""
        for model_id in list(self._loaded.keys()):
            self.release(model_id)

    def _evict_lru(self) -> None:
        """가장 오래 사용하지 않은 모델 해제"""
        if not self._loaded:
            return
        oldest_id = min(self._loaded, key=self._loaded.get)
        self.release(oldest_id)

    def get_status(self) -> dict:
        """현재 레지스트리 상태 반환 (디버깅용)"""
        return {
            "max_vram_mb": self.max_vram_mb,
            "current_vram_mb": self._current_vram_mb,
            "registered": list(self._runners.keys()),
            "loaded": list(self._loaded.keys()),
        }
```

### 3.3 모델 목록 및 VRAM 예산

| 모델 ID | 용도 | 추정 VRAM | 동시 로드 가능 여부 (12GB 기준) |
| :--- | :--- | :--- | :--- |
| `densepose` | 인체 포즈 매핑 | ~2GB | ✓ (전처리 단계) |
| `sam2` | 세그멘테이션 마스킹 | ~3GB | ✓ (전처리 단계, densepose와 동시 가능) |
| `garment-classifier` | 의류 카테고리 분류 | ~500MB | ✓ (경량) |
| `kolors-vton` | 메인 VTON 추론 | ~8GB (FP16) | ✗ (전처리 모델 해제 후 로드) |
| `face-restorer` | 얼굴 보존 후처리 | ~2GB | ✗ (kolors 해제 후 로드) |

**실행 순서에 따른 VRAM 흐름**:
```
[Phase A] densepose(2G) + sam2(3G) + classifier(0.5G) = 5.5GB → 전처리 완료
[Phase B] 전부 해제 → kolors-vton(8G) 로드 = 8GB → 추론 완료
[Phase C] kolors 해제 → face-restorer(2G) 로드 = 2GB → 후처리 완료
```

---

## 4. PipelineOrchestrator — `engine/orchestrator.py`

Step들을 순서대로 실행하고, 진행 상태를 발행하는 **지휘자**입니다.

```python
# engine/orchestrator.py
import time
import json
import logging
from typing import Callable, Optional
from engine.interfaces import PipelineStep, PipelineContext, PipelineStepError
from engine.registry import ModelRegistry

logger = logging.getLogger(__name__)

class PipelineOrchestrator:
    """파이프라인 Step들을 순차 실행하고 진행 상태를 발행합니다."""

    def __init__(
        self,
        registry: ModelRegistry,
        progress_callback: Optional[Callable] = None,  # async fn(step, pct, **extra)
    ):
        self.registry = registry
        self.progress_callback = progress_callback
        self._steps: list[PipelineStep] = []

    def add_step(self, step: PipelineStep) -> "PipelineOrchestrator":
        """Step 추가. 체이닝 가능: orchestrator.add_step(a).add_step(b)"""
        self._steps.append(step)
        return self

    async def run(self, ctx: PipelineContext) -> PipelineContext:
        """전체 파이프라인 실행"""
        logger.info(f"[Pipeline] Starting job {ctx.job_id}, steps: {[s.name for s in self._steps]}")

        for step in self._steps:
            step_start = time.time()

            try:
                # GPU 모델 사전 로드
                for model_id in step.get_required_models():
                    self.registry.ensure_loaded(model_id)

                # Progress: Step 시작
                start_pct, end_pct = step.progress_range
                await self._emit_progress(step.name, start_pct)

                # Step 실행
                ctx = step.execute(ctx)

                # Timing 기록
                elapsed_ms = int((time.time() - step_start) * 1000)
                ctx.timing[step.name] = elapsed_ms

                # GPU 모델 해제 (다음 Step이 다른 모델을 필요로 할 수 있으므로)
                if step.requires_gpu():
                    for model_id in step.get_required_models():
                        # 다음 Step도 같은 모델이 필요하면 유지
                        next_needed = self._next_step_needs(step, model_id)
                        if not next_needed:
                            self.registry.release(model_id)

                # Progress: Step 완료
                await self._emit_progress(f"{step.name}_done", end_pct)

                logger.info(f"[Pipeline] Step '{step.name}' completed in {elapsed_ms}ms")

            except PipelineStepError as e:
                ctx.errors.append({"step": e.step_name, "error": e.message})
                await self._emit_progress("failed", 0, error=e.message)
                logger.error(f"[Pipeline] Step '{step.name}' failed: {e.message}")

                if not e.recoverable:
                    raise
                # recoverable error: 다음 Step으로 넘어가지 않고 중단
                break

            except Exception as e:
                ctx.errors.append({"step": step.name, "error": str(e)})
                await self._emit_progress("failed", 0, error=str(e))
                logger.exception(f"[Pipeline] Unexpected error in '{step.name}'")
                raise

        return ctx

    def _next_step_needs(self, current_step: PipelineStep, model_id: str) -> bool:
        """다음 Step이 같은 모델을 필요로 하는지 확인"""
        found_current = False
        for step in self._steps:
            if step is current_step:
                found_current = True
                continue
            if found_current:
                if model_id in step.get_required_models():
                    return True
                break  # 바로 다음 Step만 체크
        return False

    async def _emit_progress(self, step: str, pct: int, **extra):
        """Progress 콜백 호출"""
        if self.progress_callback:
            await self.progress_callback(step=step, pct=pct, **extra)
```

---

## 5. 각 Step 상세 명세

### 5.1 InputValidator — `engine/steps/input_validator.py`

```
파일: engine/steps/input_validator.py
인터페이스: PipelineStep
GPU 필요: No
필요 모델: garment-classifier (의류 이미지 검증 시)
Progress 범위: (0, 10)

입력: ctx.person_image_path, ctx.garment_image_path
출력: ctx.validation_result, ctx.garment_type (auto-detect 결과)
실패 조건: ValidationLevel.REJECT → PipelineStepError(recoverable=False)
```

**검증 항목 (config/validation.yaml에서 임계값 로드)**:

| 항목 | 검증 대상 | 메서드 | 의존성 |
| :--- | :--- | :--- | :--- |
| 해상도 | person + garment | `_check_resolution()` | PIL |
| 밝기 | person | `_check_brightness()` | numpy (평균 휘도) |
| 인물 수 | person | `_check_person_count()` | YOLO 또는 MediaPipe |
| 인물 비율 | person | `_check_person_ratio()` | bounding box 면적 |
| 포즈 적합도 | person | `_check_pose()` | MediaPipe Pose |
| 배경 복잡도 | person | `_check_background()` | Canny edge density |
| 의류 감지 | garment | `_check_garment()` | garment-classifier |

**구현 골격**:
```python
class InputValidatorStep(PipelineStep):
    name = "input_validation"
    progress_range = (0, 10)

    def __init__(self, config: dict):
        self.thresholds = config  # validation.yaml에서 로드

    def execute(self, ctx: PipelineContext) -> PipelineContext:
        person_img = load_image(ctx.person_image_path)
        garment_img = load_image(ctx.garment_image_path)

        checks = {}
        messages = []

        # 각 검증 실행
        checks["resolution"] = self._check_resolution(person_img)
        checks["brightness"] = self._check_brightness(person_img)
        checks["person_count"] = self._check_person_count(person_img)
        # ... (모든 항목)

        # 종합 판정
        level = self._aggregate(checks)
        ctx.validation_result = {"level": level.value, "checks": checks, "messages": messages}

        if level == ValidationLevel.REJECT:
            raise PipelineStepError(
                self.name,
                f"입력 검증 실패: {'; '.join(messages)}",
                recoverable=False,
            )

        return ctx
```

### 5.2 GarmentRouter — `engine/steps/garment_router.py`

```
파일: engine/steps/garment_router.py
인터페이스: PipelineStep
GPU 필요: Yes (경량 분류 모델)
필요 모델: ['garment-classifier']
Progress 범위: (10, 15)

입력: ctx.garment_image_path, ctx.garment_type_override
출력: ctx.garment_type, ctx.mask_config
```

**분류 결과에 따른 설정 매핑**:

```python
class GarmentRouterStep(PipelineStep):
    name = "garment_routing"
    progress_range = (10, 15)

    SEGMENT_MAP = {
        GarmentType.TOP:    [1, 2, 15, 17],
        GarmentType.BOTTOM: [3, 7, 8, 9, 10],
        GarmentType.DRESS:  [1, 2, 3, 7, 8, 9, 10, 15, 17],
        GarmentType.OUTER:  [1, 2, 15, 16, 17, 18],
    }
    MASK_CONFIG = {
        GarmentType.TOP:    {"upper": "neck", "lower": "waist", "preserve": ["hands","face","hair"], "dilation": 10},
        GarmentType.BOTTOM: {"upper": "waist", "lower": "ankle", "preserve": ["shoes"], "dilation": 8},
        GarmentType.DRESS:  {"upper": "neck", "lower": "ankle", "preserve": ["hands","face","hair","shoes"], "dilation": 12},
        GarmentType.OUTER:  {"upper": "neck", "lower": "waist", "preserve": ["inner","hands","face","hair"], "overlay": True, "dilation": 15},
    }

    def requires_gpu(self): return True
    def get_required_models(self): return ["garment-classifier"]

    def execute(self, ctx: PipelineContext) -> PipelineContext:
        # 사용자 지정이 있으면 자동 분류 생략
        if ctx.garment_type_override:
            ctx.garment_type = GarmentType(ctx.garment_type_override)
        else:
            classifier = self.registry.ensure_loaded("garment-classifier")
            ctx.garment_type = GarmentType(classifier.run(ctx.garment_image_path))

        ctx.mask_config = self.MASK_CONFIG[ctx.garment_type]
        ctx.mask_config["segments"] = self.SEGMENT_MAP[ctx.garment_type]
        return ctx
```

### 5.3 PreProcessor — `engine/steps/preprocessor.py`

```
파일: engine/steps/preprocessor.py
인터페이스: PipelineStep
GPU 필요: Yes
필요 모델: ['densepose', 'sam2']
Progress 범위: (15, 35)

입력: ctx.person_image_path, ctx.garment_type, ctx.mask_config
출력: ctx.densepose_map, ctx.segmentation_mask
```

**핵심 로직**:
1. DensePose로 인체 표면 맵 생성 → `ctx.densepose_map`
2. `ctx.mask_config["segments"]`에 해당하는 DensePose 영역만 추출
3. SAM 2로 해당 영역의 정밀 마스크 생성 → `ctx.segmentation_mask`
4. `ctx.mask_config["preserve"]` 영역은 마스크에서 제외 (손, 얼굴 등)
5. `ctx.mask_config["dilation"]`만큼 마스크 팽창 (경계 부드럽게)

### 5.4 KolorsVTONRunner — `engine/steps/kolors_runner.py`

```
파일: engine/steps/kolors_runner.py
인터페이스: PipelineStep
GPU 필요: Yes
필요 모델: ['kolors-vton']
Progress 범위: (35, 75)

입력: ctx.person_image_path, ctx.garment_image_path, ctx.segmentation_mask, ctx.densepose_map, ctx.prompt_*
출력: ctx.result_image
```

**핵심 로직**:
1. PromptEngine에서 카테고리에 맞는 프롬프트 생성
2. Kolors-VTON 파이프라인에 입력:
   - person image (1024x1024 리사이즈)
   - garment image (1024x1024 리사이즈)
   - mask
   - densepose map
   - positive/negative prompt
3. 추론 파라미터: `config/models.yaml`에서 로드 (guidance_scale, num_steps, seed 등)
4. `vae_tiling` 활성화 (메모리 절감)

**ModelRunner 구현**:
```python
class KolorsVTONModel(ModelRunner):
    model_id = "kolors-vton"
    estimated_vram_mb = 8000

    def __init__(self, config: dict):
        self.model_path = config["model_path"]  # "Kwai-Kolors/Kolors-Virtual-Try-On"
        self.pipeline = None

    def load(self, device="cuda"):
        from diffusers import KolorsVirtualTryOnPipeline  # 또는 커스텀 파이프라인
        self.pipeline = KolorsVirtualTryOnPipeline.from_pretrained(
            self.model_path,
            torch_dtype=torch.float16,
        ).to(device)
        self.pipeline.enable_vae_tiling()
        if hasattr(self.pipeline, 'enable_xformers_memory_efficient_attention'):
            self.pipeline.enable_xformers_memory_efficient_attention()

    def unload(self):
        if self.pipeline:
            self.pipeline.to("cpu")
            del self.pipeline
            self.pipeline = None
            gc.collect()
            torch.cuda.empty_cache()

    def is_loaded(self):
        return self.pipeline is not None

    def run(self, person_img, garment_img, mask, densepose, prompt_pos, prompt_neg, **params):
        return self.pipeline(
            image=person_img,
            garment_image=garment_img,
            mask_image=mask,
            densepose_image=densepose,
            prompt=prompt_pos,
            negative_prompt=prompt_neg,
            **params,
        ).images[0]
```

### 5.5 PostProcessor — `engine/steps/postprocessor.py`

```
파일: engine/steps/postprocessor.py
인터페이스: PipelineStep
GPU 필요: Yes
필요 모델: ['face-restorer']
Progress 범위: (75, 90)

입력: ctx.result_image, ctx.person_image_path (얼굴 참조용)
출력: ctx.postprocessed_image
```

**핵심 로직**:
1. 원본에서 얼굴 영역 검출 (bbox)
2. 결과 이미지의 동일 영역에 Face Restoration 적용
3. 복원된 얼굴을 결과 이미지에 블렌딩 (Poisson blending 또는 feathered mask)
4. 최종 이미지 해상도 조정

> **인터페이스 추상화**: `FaceRestorer(ModelRunner)` ABC를 별도 정의하여, GFPGAN/CodeFormer/RestoreFormer를 자유롭게 교체 가능.

### 5.6 QualityChecker — `engine/steps/quality_checker.py`

```
파일: engine/steps/quality_checker.py
인터페이스: PipelineStep
GPU 필요: Yes (ArcFace만)
필요 모델: ['arcface'] (선택적)
Progress 범위: (90, 100)

입력: ctx.person_image_path, ctx.postprocessed_image
출력: ctx.qa_scores, ctx.qa_passed
실패 조건: 임계값 미달 + 재추론 가능 → PipelineStepError(recoverable=True)
```

**메트릭 구현 — 플러그인 패턴**:
```python
class QualityCheckerStep(PipelineStep):
    name = "quality_check"
    progress_range = (90, 100)

    def __init__(self, metrics: list[QualityMetric], max_retries: int = 2):
        self.metrics = metrics        # [SSIMMetric(), LPIPSMetric(), ArcFaceMetric()]
        self.max_retries = max_retries

    def execute(self, ctx: PipelineContext) -> PipelineContext:
        original = load_image(ctx.person_image_path)
        generated = ctx.postprocessed_image

        scores = {}
        all_passed = True
        for metric in self.metrics:
            score = metric.compute(original, generated)
            passed = metric.passed(original, generated)
            scores[metric.name] = {"score": score, "threshold": metric.threshold(), "passed": passed}
            if not passed:
                all_passed = False

        ctx.qa_scores = scores
        ctx.qa_passed = all_passed

        if not all_passed and ctx.retry_count < self.max_retries:
            ctx.retry_count += 1
            raise PipelineStepError(
                self.name,
                f"품질 미달 (retry {ctx.retry_count}/{self.max_retries})",
                recoverable=True,  # Worker가 재추론 시도
            )

        return ctx
```

---

## 6. Worker 생명주기 — `engine/worker.py`

### 6.1 시작 흐름

```
Worker 프로세스 시작
  │
  ├─ 1. 설정 로드 (config/*.yaml)
  ├─ 2. ModelRegistry 초기화 (모델 Runner 등록, 로드는 하지 않음)
  ├─ 3. PipelineOrchestrator 초기화 (Step 등록)
  ├─ 4. Redis 연결
  ├─ 5. Warm-up 추론 (선택적, 첫 요청 지연 방지)
  │     └─ 더미 이미지로 전체 파이프라인 1회 실행
  ├─ 6. 메인 루프 진입
  │     └─ BRPOP ["job_queue:priority", "job_queue:normal"] (무한 대기)
  │           │
  │           ├─ Job 수신 → process_job(job)
  │           │   ├─ Progress 콜백: Redis PUBLISH
  │           │   ├─ Orchestrator.run(ctx)
  │           │   ├─ QA 실패 + recoverable → seed 변경 후 kolors_runner부터 재실행
  │           │   ├─ 성공 → 결과 저장 + Redis SET result + PUBLISH completed
  │           │   └─ 실패 → Redis SET status=failed + PUBLISH failed
  │           │
  │           └─ (다음 Job 대기)
  │
  └─ Graceful Shutdown (SIGTERM)
       ├─ 현재 Job 완료 대기
       ├─ ModelRegistry.release_all()
       └─ Redis 연결 종료
```

### 6.2 재추론 로직

```python
# engine/worker.py (process_job 내부)
async def process_job(self, job: dict):
    ctx = PipelineContext(
        job_id=job["job_id"],
        person_image_path=job["person_path"],
        garment_image_path=job["garment_path"],
        garment_type_override=job.get("garment_type"),
    )

    max_retries = 2
    retry_from_step = None  # 재추론 시 시작할 Step 이름

    for attempt in range(max_retries + 1):
        try:
            if retry_from_step:
                # 재추론: kolors_runner부터 재실행 (seed 변경)
                ctx.inference_params["seed_offset"] = attempt * 42
                ctx = await self.orchestrator.run_from(ctx, start_step=retry_from_step)
            else:
                ctx = await self.orchestrator.run(ctx)
            break  # 성공

        except PipelineStepError as e:
            if e.recoverable and attempt < max_retries:
                retry_from_step = "kolors_inference"  # 추론 단계부터 재시도
                await self._publish(ctx.job_id, "retrying", 50,
                    detail=f"재추론 {attempt+1}/{max_retries}")
                continue
            else:
                await self._publish(ctx.job_id, "failed", 0, error=e.message)
                return

    # 최종 결과 저장
    # ...
```

### 6.3 Graceful Shutdown

```python
import signal
import asyncio

class InferenceWorker:
    def __init__(self, ...):
        self._running = True
        self._current_job = None
        signal.signal(signal.SIGTERM, self._handle_shutdown)
        signal.signal(signal.SIGINT, self._handle_shutdown)

    def _handle_shutdown(self, signum, frame):
        logger.info("[Worker] Shutdown signal received. Finishing current job...")
        self._running = False

    async def run_forever(self):
        while self._running:
            raw = await self.redis.brpop(
                ["job_queue:priority", "job_queue:normal"],
                timeout=1  # 1초마다 shutdown 체크
            )
            if raw is None:
                continue  # timeout, 다시 루프
            _, data = raw
            self._current_job = json.loads(data)
            await self.process_job(self._current_job)
            self._current_job = None

        # Shutdown cleanup
        self.registry.release_all()
        await self.redis.close()
        logger.info("[Worker] Shutdown complete.")
```

---

## 7. PromptEngine — `engine/prompt/prompt_engine.py`

```
파일: engine/prompt/prompt_engine.py
설정 파일: config/prompts.yaml
역할: 카테고리·실험 ID에 따라 최종 프롬프트 문자열을 조립
```

상세 구현은 v2.1 섹션 10과 동일. YAML 템플릿 + 변수 치환 + A/B 실험 지원.

---

## 8. 확장 포인트 정리

| 확장 시나리오 | 변경 범위 | 방법 |
| :--- | :--- | :--- |
| 새 VTON 모델 추가 | `engine/steps/` 내 새 Runner 작성 | `ModelRunner` 구현 + `models.yaml`에 등록 |
| 새 QA 메트릭 추가 | `QualityMetric` 구현체 추가 | `qa.yaml`에 임계값 추가, QualityChecker에 주입 |
| 새 의류 카테고리 추가 | `garment_router.py` 내 매핑 추가 | `GarmentType` enum + SEGMENT_MAP + MASK_CONFIG 확장 |
| 새 얼굴 보존 모델 교체 | `postprocessor.py` 내 Runner 교체 | `FaceRestorer` 새 구현체 작성 |
| 멀티 GPU Worker | Worker 인스턴스 추가 | `docker-compose`에서 `inference` 서비스 `scale=N` |
| 새 파이프라인 Step 추가 | `PipelineStep` 구현 + Orchestrator에 등록 | `orchestrator.add_step()` 순서에 삽입 |
