# spec/05 — 설정·인프라·배포 상세 설계

> 이 문서는 설정 파일 체계, Docker Compose, 환경별 분기, MLflow 연동, 로깅 전략을 정의합니다.

---

## 1. YAML 설정 체계

모든 튜닝 가능한 값은 `config/` 디렉토리의 YAML 파일로 외부화합니다.
코드에서는 `config_loader`를 통해 접근하며, 환경변수로 개별 값을 오버라이드할 수 있습니다.

### 1.1 설정 파일 목록

| 파일 | 내용 | 변경 빈도 |
| :--- | :--- | :--- |
| `config/app.yaml` | 서버 포트, 환경 모드, CORS, 로그 레벨 | 낮음 |
| `config/models.yaml` | 모델 경로, 추론 파라미터, VRAM 예산 | 중간 |
| `config/prompts.yaml` | 프롬프트 템플릿, A/B 실험 정의 | 높음 |
| `config/validation.yaml` | 입력 검증 임계값 | 중간 |
| `config/qa.yaml` | QA 메트릭 임계값 | 중간 |
| `config/tiers.yaml` | 티어별 제한/기능 정의 | 낮음 |

### 1.2 각 설정 파일 상세

#### `config/app.yaml`
```yaml
env: "development"        # development | production
debug: true

server:
  api_host: "0.0.0.0"
  api_port: 8000

redis:
  url: "redis://localhost:6379/0"

database:
  url: "sqlite+aiosqlite:///data/db/fiti.db"

storage:
  backend: "local"          # local | s3
  local_path: "./data"
  # s3_bucket: ""
  # s3_region: ""

auth:
  disabled: true            # 개발 시 인증 우회
  jwt_secret: "dev-secret-change-in-production"
  access_token_expire_min: 15
  refresh_token_expire_days: 7

logging:
  level: "INFO"             # DEBUG | INFO | WARNING | ERROR
  format: "json"            # json | text
```

#### `config/models.yaml`
```yaml
registry:
  max_vram_mb: 12000        # GPU VRAM 예산 (MB)
  device: "cuda"

models:
  densepose:
    model_path: "./models/densepose"
    estimated_vram_mb: 2000

  sam2:
    model_path: "./models/sam2"
    estimated_vram_mb: 3000

  garment-classifier:
    model_path: "./models/garment-classifier"
    estimated_vram_mb: 500

  kolors-vton:
    model_path: "Kwai-Kolors/Kolors-Virtual-Try-On"   # HuggingFace에서 자동 다운로드
    estimated_vram_mb: 8000
    inference:
      num_inference_steps: 30
      guidance_scale: 7.5
      seed: null              # null이면 랜덤
      target_resolution: 1024
      enable_vae_tiling: true
      enable_xformers: true

  face-restorer:
    model_path: "./models/gfpgan"       # GFPGAN (Apache 2.0)
    estimated_vram_mb: 2000
    restore_strength: 0.7               # 0.0~1.0 (높을수록 강한 보정)
```

#### `config/validation.yaml`
```yaml
person_image:
  min_resolution: [512, 512]
  max_resolution: [4096, 4096]
  brightness_range: [40, 220]           # 평균 휘도 (0~255)
  max_person_count: 1
  person_ratio_range: [0.30, 0.85]      # 이미지 대비 인물 영역 비율
  pose_max_angle: 30                    # 정면 기준 최대 회전 각도
  background_edge_threshold: 0.5        # Canny edge density (0~1)

garment_image:
  min_resolution: [256, 256]
  background_tolerance: 0.3             # 배경 복잡도 허용치
```

#### `config/qa.yaml`
```yaml
metrics:
  ssim:
    enabled: true
    threshold: 0.75           # 이상이면 통과
    comparison: ">="

  lpips:
    enabled: true
    threshold: 0.35           # 이하면 통과
    comparison: "<="

  arcface:
    enabled: true
    threshold: 0.60           # 이상이면 통과
    comparison: ">="

retry:
  max_retries: 2
  seed_offset_per_retry: 42
```

### 1.3 Config Loader

```python
# config/loader.py
import os
import yaml
from pathlib import Path
from functools import lru_cache

CONFIG_DIR = Path(__file__).parent

@lru_cache()
def load_config(filename: str) -> dict:
    """YAML 설정 파일 로드. 환경변수로 오버라이드 가능."""
    path = CONFIG_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with open(path) as f:
        config = yaml.safe_load(f)

    return config

def get_app_config() -> dict:
    return load_config("app.yaml")

def get_models_config() -> dict:
    return load_config("models.yaml")

def get_prompts_config() -> dict:
    return load_config("prompts.yaml")

def get_validation_config() -> dict:
    return load_config("validation.yaml")

def get_qa_config() -> dict:
    return load_config("qa.yaml")

def get_tiers_config() -> dict:
    return load_config("tiers.yaml")
```

---

## 2. 환경변수 관리

### 2.1 `.env.example`

```bash
# ─── 앱 환경 ───
ENV=development
DEBUG=true

# ─── 서버 ───
API_HOST=0.0.0.0
API_PORT=8000

# ─── Redis ───
REDIS_URL=redis://localhost:6379/0

# ─── Database ───
DATABASE_URL=sqlite+aiosqlite:///data/db/fiti.db
# DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/fiti

# ─── Storage ───
STORAGE_BACKEND=local
STORAGE_LOCAL_PATH=./data
# S3_BUCKET=fiti-storage
# S3_REGION=ap-northeast-2

# ─── Auth ───
AUTH_DISABLED=true
JWT_SECRET_KEY=dev-secret-must-change-in-production-min-32chars

# ─── GPU ───
CUDA_VISIBLE_DEVICES=0
MODEL_CACHE_DIR=./models

# ─── MLflow ───
MLFLOW_TRACKING_URI=http://localhost:5000
```

### 2.2 환경변수 우선순위

```
환경변수 > .env 파일 > config/*.yaml 기본값
```

---

## 3. Docker Compose

### 3.1 기본 구성 — `docker-compose.yml`

```yaml
version: "3.9"

services:
  api:
    build:
      context: .
      dockerfile: docker/Dockerfile.api
    ports:
      - "${API_PORT:-8000}:8000"
    volumes:
      - ./data:/app/data
      - ./config:/app/config
    env_file: .env
    depends_on:
      redis:
        condition: service_healthy
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 10s
      timeout: 5s
      retries: 3

  worker:
    build:
      context: .
      dockerfile: docker/Dockerfile.worker
    volumes:
      - ./models:/app/models
      - ./data:/app/data
      - ./config:/app/config
    env_file: .env
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
    depends_on:
      redis:
        condition: service_healthy
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis-data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    restart: unless-stopped

  testui:
    build:
      context: .
      dockerfile: docker/Dockerfile.testui
    ports:
      - "8501:8501"
    environment:
      - API_URL=http://api:8000
    depends_on:
      - api

volumes:
  redis-data:
```

### 3.2 개발 오버라이드 — `docker-compose.dev.yml`

```yaml
# 개발 전용 오버라이드: 코드 핫 리로드 + MLflow 추가
version: "3.9"

services:
  api:
    volumes:
      - ./api:/app/api              # 코드 마운트 (핫 리로드)
    command: uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
    environment:
      - AUTH_DISABLED=true

  worker:
    volumes:
      - ./engine:/app/engine        # 코드 마운트

  mlflow:
    image: ghcr.io/mlflow/mlflow:v2.15.0
    ports:
      - "5000:5000"
    command: >
      mlflow server --host 0.0.0.0 --port 5000
      --backend-store-uri sqlite:///mlflow/mlflow.db
      --default-artifact-root /mlflow/artifacts
    volumes:
      - mlflow-data:/mlflow

volumes:
  mlflow-data:
```

**실행 명령**:
```bash
# 개발 환경 (MLflow 포함, 핫 리로드)
docker compose -f docker-compose.yml -f docker-compose.dev.yml up

# 프로덕션 (MLflow 제외, 인증 활성화)
docker compose up
```

### 3.3 Dockerfile

#### `docker/Dockerfile.api`
```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY pyproject.toml .
RUN pip install --no-cache-dir -e ".[api]"

COPY api/ api/
COPY config/ config/

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

#### `docker/Dockerfile.worker`
```dockerfile
FROM nvidia/cuda:12.4.0-runtime-ubuntu22.04

RUN apt-get update && apt-get install -y python3 python3-pip && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml .
RUN pip install --no-cache-dir -e ".[engine]"

COPY engine/ engine/
COPY config/ config/

CMD ["python3", "-m", "engine.worker"]
```

#### `docker/Dockerfile.testui`
```dockerfile
FROM python:3.11-slim

WORKDIR /app
RUN pip install --no-cache-dir streamlit requests Pillow

COPY test_ui/ .

CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

---

## 4. MLflow 실험 추적

### 4.1 추적 항목

| 카테고리 | 키 | 값 예시 |
| :--- | :--- | :--- |
| **파라미터** | `model_id` | "kolors-vton" |
| | `garment_type` | "top" |
| | `guidance_scale` | 7.5 |
| | `num_inference_steps` | 30 |
| | `seed` | 12345 |
| | `prompt_template` | "top_v1" |
| | `face_restore_strength` | 0.7 |
| **메트릭** | `ssim` | 0.82 |
| | `lpips` | 0.21 |
| | `arcface_cosine` | 0.75 |
| | `inference_time_ms` | 3200 |
| | `vram_peak_mb` | 9800 |
| | `retry_count` | 0 |
| **아티팩트** | `input/person.jpg` | (이미지) |
| | `input/garment.jpg` | (이미지) |
| | `output/result.jpg` | (이미지) |
| | `debug/mask.png` | (이미지) |
| | `debug/densepose.png` | (이미지) |

### 4.2 Experiment Logger — `engine/tracking/experiment_logger.py`

```python
# engine/tracking/experiment_logger.py
import os
import mlflow
from engine.interfaces import PipelineContext

class ExperimentLogger:
    def __init__(self, experiment_name: str = "kolors-vton"):
        tracking_uri = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
        mlflow.set_tracking_uri(tracking_uri)
        mlflow.set_experiment(experiment_name)

    def log_run(self, ctx: PipelineContext) -> str | None:
        """파이프라인 완료 후 전체 결과를 MLflow에 기록"""
        try:
            with mlflow.start_run() as run:
                # 파라미터
                mlflow.log_params({
                    "job_id": ctx.job_id,
                    "garment_type": ctx.garment_type.value if ctx.garment_type else "unknown",
                    **ctx.inference_params,
                })

                # 메트릭
                if ctx.qa_scores:
                    for metric_name, metric_data in ctx.qa_scores.items():
                        mlflow.log_metric(metric_name, metric_data["score"])

                # 타이밍
                for step_name, elapsed_ms in ctx.timing.items():
                    mlflow.log_metric(f"time_{step_name}_ms", elapsed_ms)

                mlflow.log_metric("retry_count", ctx.retry_count)

                # 아티팩트 (이미지)
                if os.path.exists(ctx.person_image_path):
                    mlflow.log_artifact(ctx.person_image_path, "input")
                if ctx.final_image_path and os.path.exists(ctx.final_image_path):
                    mlflow.log_artifact(ctx.final_image_path, "output")

                return run.info.run_id

        except Exception as e:
            # MLflow 실패가 파이프라인을 중단시키면 안 됨
            import logging
            logging.warning(f"MLflow logging failed: {e}")
            return None
```

---

## 5. 로깅 전략

### 5.1 로그 포맷

개발 환경: 사람이 읽기 좋은 텍스트 포맷.
상용 환경: 구조화된 JSON 포맷 (ELK, CloudWatch 연동).

```python
# 로깅 설정 초기화
import logging
import json

def setup_logging(level: str = "INFO", format: str = "text"):
    if format == "json":
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
    else:
        logging.basicConfig(
            level=level,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )

class JsonFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps({
            "ts": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "module": record.module,
        })
```

### 5.2 로거 네이밍

| 로거 이름 | 용도 |
| :--- | :--- |
| `api.access` | HTTP 요청/응답 로그 |
| `api.auth` | 인증 관련 이벤트 |
| `engine.worker` | Worker 생명주기 |
| `engine.pipeline` | 파이프라인 실행 로그 |
| `engine.registry` | 모델 로드/해제 이벤트 |
| `engine.qa` | QA 결과 로그 |

---

## 6. 확장 포인트

| 확장 시나리오 | 변경 범위 |
| :--- | :--- |
| K8s 전환 | Docker Compose → Helm Chart 변환 |
| 로그 수집 (ELK) | JSON 포맷 + Filebeat 사이드카 |
| 설정 서버 (Consul 등) | `config_loader.py`에 원격 설정 소스 추가 |
| GPU 모니터링 | NVIDIA DCGM + Prometheus + Grafana |
| 멀티 Worker 스케일링 | `docker compose up --scale worker=N` |
