# spec/06 — 테스트 전략 및 최소 테스트 UI 설계

> 이 문서는 테스트 구조, 픽스처, 각 테스트 파일의 커버리지 범위, 최소 테스트 UI 사양을 정의합니다.

---

## 1. 테스트 계층 구조

```
tests/
├── conftest.py                 # 공통 픽스처 (Redis mock, DB mock, Storage mock)
├── fixtures/                   # 테스트용 이미지 데이터
│   ├── person_valid.jpg        # 정상 인물 이미지 (1024x1024)
│   ├── person_dark.jpg         # 너무 어두운 이미지
│   ├── person_multi.jpg        # 인물 여러 명
│   ├── person_lowres.jpg       # 저해상도 (128x128)
│   ├── garment_top.jpg         # 상의
│   ├── garment_bottom.jpg      # 하의
│   ├── garment_dress.jpg       # 원피스
│   └── garment_outer.jpg       # 아우터
│
├── unit/                       # 단위 테스트 (외부 의존성 없음)
│   ├── test_input_validator.py
│   ├── test_garment_router.py
│   ├── test_prompt_engine.py
│   ├── test_quality_checker.py
│   ├── test_rate_limiter.py
│   ├── test_jwt_handler.py
│   └── test_config_loader.py
│
├── integration/                # 통합 테스트 (Redis, DB 실제 사용)
│   ├── test_job_lifecycle.py
│   ├── test_sse_stream.py
│   ├── test_storage_adapters.py
│   └── test_auth_flow.py
│
└── e2e/                        # E2E 테스트 (전체 시스템)
    └── test_full_pipeline.py
```

---

## 2. 공통 픽스처 — `tests/conftest.py`

```python
# tests/conftest.py
import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from pathlib import Path

FIXTURES_DIR = Path(__file__).parent / "fixtures"

# ─── 이벤트 루프 ───
@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()

# ─── Redis Mock ───
@pytest.fixture
def mock_redis():
    redis = AsyncMock()
    redis.get = AsyncMock(return_value=None)
    redis.set = AsyncMock(return_value=True)
    redis.lpush = AsyncMock(return_value=1)
    redis.brpop = AsyncMock(return_value=None)
    redis.publish = AsyncMock(return_value=1)
    redis.pipeline = MagicMock()
    return redis

# ─── DB Mock ───
@pytest.fixture
def mock_db():
    db = AsyncMock()
    db.create_user = AsyncMock()
    db.get_user = AsyncMock(return_value=None)
    db.get_user_by_email = AsyncMock(return_value=None)
    db.create_job = AsyncMock()
    return db

# ─── Storage Mock ───
@pytest.fixture
def mock_storage():
    storage = AsyncMock()
    storage.save = AsyncMock(return_value="/data/uploads/test/person.jpg")
    storage.load = AsyncMock(return_value=b"fake_image_data")
    storage.exists = AsyncMock(return_value=True)
    return storage

# ─── 테스트 이미지 ───
@pytest.fixture
def valid_person_image():
    return FIXTURES_DIR / "person_valid.jpg"

@pytest.fixture
def valid_garment_top():
    return FIXTURES_DIR / "garment_top.jpg"

# ─── 테스트용 PipelineContext ───
@pytest.fixture
def sample_context():
    from engine.interfaces import PipelineContext
    return PipelineContext(
        job_id="test-job-001",
        person_image_path=str(FIXTURES_DIR / "person_valid.jpg"),
        garment_image_path=str(FIXTURES_DIR / "garment_top.jpg"),
    )

# ─── FastAPI 테스트 클라이언트 ───
@pytest.fixture
def api_client():
    from fastapi.testclient import TestClient
    from api.main import create_app
    app = create_app()
    # 의존성 오버라이드
    app.dependency_overrides[get_redis] = lambda: mock_redis()
    app.dependency_overrides[get_db] = lambda: mock_db()
    return TestClient(app)
```

---

## 3. 단위 테스트 상세

### 3.1 `test_input_validator.py`

| 테스트 케이스 | 입력 | 기대 결과 |
| :--- | :--- | :--- |
| `test_valid_image_passes` | 정상 이미지 | PASS |
| `test_low_resolution_rejects` | 128x128 이미지 | REJECT + "해상도가 너무 낮습니다" |
| `test_dark_image_warns` | 평균 휘도 20 | WARNING + "조명이 너무 어둡습니다" |
| `test_bright_image_warns` | 평균 휘도 240 | WARNING + "조명이 너무 밝습니다" |
| `test_no_person_rejects` | 배경만 있는 이미지 | REJECT + "인물이 감지되지 않습니다" |
| `test_multi_person_rejects` | 인물 2명 | REJECT + "인물이 여러 명입니다" |
| `test_garment_no_bg_passes` | 깔끔한 의류 이미지 | PASS |

```python
# tests/unit/test_input_validator.py
def test_valid_image_passes(valid_person_image):
    validator = InputValidatorStep(config=load_validation_config())
    ctx = PipelineContext(job_id="test", person_image_path=str(valid_person_image), ...)
    result = validator.execute(ctx)
    assert result.validation_result["level"] == "pass"

def test_low_resolution_rejects():
    # 128x128 이미지 생성
    img = create_test_image(128, 128)
    ...
    with pytest.raises(PipelineStepError) as exc:
        validator.execute(ctx)
    assert "해상도" in exc.value.message
```

### 3.2 `test_garment_router.py`

| 테스트 케이스 | 기대 결과 |
| :--- | :--- |
| `test_top_classification` | GarmentType.TOP + 올바른 세그먼트 |
| `test_bottom_classification` | GarmentType.BOTTOM |
| `test_dress_classification` | GarmentType.DRESS |
| `test_outer_classification` | GarmentType.OUTER |
| `test_manual_override` | garment_type_override 설정 시 분류기 호출 안 됨 |
| `test_mask_config_correctness` | 카테고리별 마스크 설정 검증 |

### 3.3 `test_prompt_engine.py`

| 테스트 케이스 | 기대 결과 |
| :--- | :--- |
| `test_top_prompt_generation` | positive에 "upper body" 포함 |
| `test_variable_substitution` | base_quality, skin_tone 등 변수 치환됨 |
| `test_experiment_override` | active 실험의 override가 반영됨 |
| `test_inactive_experiment_ignored` | active=false인 실험은 무시 |
| `test_unknown_category_raises` | 존재하지 않는 카테고리 → KeyError |

### 3.4 `test_quality_checker.py`

| 테스트 케이스 | 기대 결과 |
| :--- | :--- |
| `test_high_quality_passes` | 모든 메트릭 통과 |
| `test_low_ssim_fails` | SSIM 0.5 → 실패 + 재추론 권장 |
| `test_high_lpips_fails` | LPIPS 0.6 → 실패 |
| `test_face_mismatch_fails` | ArcFace 0.3 → 실패 |
| `test_retry_limit_exceeded` | retry_count >= max → recoverable=False |

### 3.5 `test_rate_limiter.py`

| 테스트 케이스 | 기대 결과 |
| :--- | :--- |
| `test_under_limit_passes` | 제한 내 요청 → 통과 |
| `test_over_minute_limit_raises_429` | 분당 초과 → HTTP 429 |
| `test_over_monthly_quota_raises_429` | 월간 초과 → HTTP 429 |
| `test_different_tiers_different_limits` | free vs premium 제한 다름 |
| `test_sliding_window_cleanup` | 60초 지난 요청은 카운트 제외 |

### 3.6 `test_jwt_handler.py`

| 테스트 케이스 | 기대 결과 |
| :--- | :--- |
| `test_create_and_verify_access` | 생성 → 검증 성공 |
| `test_create_and_verify_refresh` | refresh 토큰 검증 |
| `test_expired_token_raises` | 만료 토큰 → JWTError |
| `test_wrong_type_raises` | access 토큰을 refresh로 검증 → 실패 |
| `test_tampered_token_raises` | 변조된 토큰 → 실패 |

---

## 4. 통합 테스트

### 4.1 `test_job_lifecycle.py`

실제 Redis를 사용하여 Job의 전체 생명주기를 검증합니다.

```python
# tests/integration/test_job_lifecycle.py
@pytest.mark.integration
async def test_full_job_lifecycle(real_redis):
    """Job 생성 → 큐 투입 → Worker 수신 → 완료 → 결과 조회"""
    # 1. Job 생성 + Redis에 메타데이터 저장
    job_data = {"job_id": "test-123", "user_id": "user-1", ...}
    await real_redis.lpush("job_queue:normal", json.dumps(job_data))

    # 2. Worker가 큐에서 수신
    _, raw = await real_redis.brpop("job_queue:normal", timeout=5)
    assert raw is not None
    received = json.loads(raw)
    assert received["job_id"] == "test-123"

    # 3. Progress 발행
    await real_redis.publish("job:test-123:progress", json.dumps({"step": "inference", "pct": 50}))

    # 4. 결과 저장
    result = {"job_id": "test-123", "result_url": "/data/results/test-123/result.jpg"}
    await real_redis.set("job:test-123:result", json.dumps(result))

    # 5. 결과 조회
    stored = await real_redis.get("job:test-123:result")
    assert json.loads(stored)["result_url"] == "/data/results/test-123/result.jpg"
```

### 4.2 `test_sse_stream.py`

FastAPI TestClient로 SSE 응답을 수신하여 이벤트 형식을 검증합니다.

### 4.3 `test_auth_flow.py`

회원가입 → 로그인 → 토큰 사용 → 갱신 → 로그아웃 전체 흐름을 검증합니다.

---

## 5. E2E 테스트

### 5.1 `test_full_pipeline.py`

GPU가 있는 환경에서만 실행 (`@pytest.mark.gpu`).

```python
@pytest.mark.gpu
@pytest.mark.e2e
async def test_end_to_end_tryon():
    """실제 이미지로 전체 파이프라인 E2E 검증.
    
    검증 항목:
    1. API 서버가 202를 반환하는가
    2. SSE로 progress 이벤트가 순서대로 오는가
    3. 최종 결과 이미지가 생성되는가
    4. QA 메트릭이 임계값을 통과하는가
    5. 결과 이미지의 해상도가 올바른가
    """
    pass  # Phase 2에서 구현
```

---

## 6. 테스트 실행 방법

```bash
# 단위 테스트만 (GPU 불필요, 빠름)
pytest tests/unit/ -v

# 통합 테스트 (Redis 필요)
pytest tests/integration/ -v -m integration

# E2E 테스트 (GPU + 전체 시스템 필요)
pytest tests/e2e/ -v -m "gpu and e2e"

# 전체
pytest tests/ -v

# 커버리지 리포트
pytest tests/ --cov=api --cov=engine --cov-report=html
```

---

## 7. 최소 테스트 UI — `test_ui/app.py`

### 7.1 설계 의도

프론트엔드를 최소화하되, **백엔드와 엔진의 전체 흐름을 수동 검증할 수 있는 UI**를 제공합니다.
Streamlit은 Python만으로 빠르게 UI를 만들 수 있어 개발 단계에 적합합니다.

### 7.2 기능 사양

| 기능 | 설명 |
| :--- | :--- |
| 이미지 업로드 | 인물 + 의류 이미지를 각각 업로드 |
| 의류 타입 선택 | auto / top / bottom / dress / outer 라디오 |
| 피팅 실행 | POST /tryon 호출 → job_id 수신 |
| 프로그레스 표시 | SSE 수신하여 프로그레스 바 + 단계 텍스트 표시 |
| 결과 표시 | 완료 시 결과 이미지 렌더링 |
| Before/After 비교 | 원본과 결과를 나란히 표시 |
| QA 스코어 표시 | SSIM, LPIPS, ArcFace 점수 표시 |
| 에러 표시 | 실패 시 에러 메시지 표시 |

### 7.3 구현 골격

```python
# test_ui/app.py
import streamlit as st
import requests
import json
import sseclient
from PIL import Image

API_URL = os.getenv("API_URL", "http://localhost:8000")

st.title("🧪 FITI VTON Test UI")

# ─── 이미지 업로드 ───
col1, col2 = st.columns(2)
with col1:
    st.subheader("인물 사진")
    person_file = st.file_uploader("Person Image", type=["jpg", "jpeg", "png"], key="person")
    if person_file:
        st.image(person_file, width=300)

with col2:
    st.subheader("의류 이미지")
    garment_file = st.file_uploader("Garment Image", type=["jpg", "jpeg", "png"], key="garment")
    if garment_file:
        st.image(garment_file, width=300)

# ─── 옵션 ───
garment_type = st.radio("의류 타입", ["auto", "top", "bottom", "dress", "outer"], horizontal=True)

# ─── 실행 ───
if st.button("🚀 피팅 시작", disabled=not (person_file and garment_file)):
    with st.spinner("작업 제출 중..."):
        # POST /tryon
        files = {
            "person_image": ("person.jpg", person_file.getvalue(), "image/jpeg"),
            "garment_image": ("garment.jpg", garment_file.getvalue(), "image/jpeg"),
        }
        data = {"garment_type": garment_type if garment_type != "auto" else None}
        resp = requests.post(f"{API_URL}/api/v1/tryon", files=files, data=data)

        if resp.status_code == 202:
            job = resp.json()
            st.success(f"작업 생성: {job['job_id']}")

            # SSE로 진행 상태 수신
            progress_bar = st.progress(0)
            status_text = st.empty()

            stream_url = f"{API_URL}{job['stream_url']}?token=dev"
            response = requests.get(stream_url, stream=True)
            client = sseclient.SSEClient(response)

            result_url = None
            for event in client.events():
                if event.event == "progress":
                    data = json.loads(event.data)
                    progress_bar.progress(data["pct"] / 100)
                    status_text.text(f"📍 {data['step']} ({data['pct']}%)")
                elif event.event == "done":
                    data = json.loads(event.data)
                    progress_bar.progress(1.0)
                    status_text.text("✅ 완료!")
                    result_url = data.get("result_url")
                    break
                elif event.event == "error":
                    data = json.loads(event.data)
                    st.error(f"❌ 실패: {data.get('error', 'Unknown error')}")
                    break

            # 결과 표시
            if result_url:
                st.subheader("결과")
                col_a, col_b = st.columns(2)
                with col_a:
                    st.caption("원본")
                    st.image(person_file, width=400)
                with col_b:
                    st.caption("피팅 결과")
                    # result_url에서 이미지 로드
                    result_resp = requests.get(f"{API_URL}/api/v1/tryon/{job['job_id']}/result")
                    if result_resp.ok:
                        result_data = result_resp.json()
                        st.image(result_data["result_url"], width=400)
                        if result_data.get("qa_scores"):
                            st.json(result_data["qa_scores"])
        else:
            st.error(f"요청 실패: {resp.status_code} - {resp.text}")
```

### 7.4 실행 방법

```bash
# Docker Compose로 실행 (API 서버와 함께)
docker compose up testui

# 또는 로컬 직접 실행
pip install streamlit requests sseclient-py Pillow
streamlit run test_ui/app.py
```

브라우저에서 `http://localhost:8501` 접속.

---

## 8. CI 파이프라인 (참고, Phase 4에서 도입)

```yaml
# .github/workflows/test.yml (향후 적용)
name: Test
on: [push, pull_request]
jobs:
  unit-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.11" }
      - run: pip install -e ".[dev]"
      - run: pytest tests/unit/ -v --cov

  integration-tests:
    runs-on: ubuntu-latest
    services:
      redis:
        image: redis:7-alpine
        ports: ["6379:6379"]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.11" }
      - run: pip install -e ".[dev]"
      - run: pytest tests/integration/ -v -m integration
```
