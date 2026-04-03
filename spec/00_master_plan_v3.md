# 🚀 FITI Next-Gen: Kolors-VTON 마스터 플랜 v3.0

> 본 문서는 전체 프로젝트의 **조감도**입니다.
> 각 모듈의 상세 구현 명세는 `spec/` 디렉토리의 개별 문서를 참조하세요.

> **v3.0 변경 요약**: 백엔드·엔진 중심 설계 전면 재구성. 프론트엔드는 최소 테스트 UI로 축소. 모듈별 상세 명세를 파일 단위로 분리. 확장 가능한 인터페이스 설계 적용.

---

## 1. 설계 원칙 (Design Principles)

본 프로젝트의 모든 코드는 아래 원칙을 따릅니다.

| 원칙 | 설명 | 적용 예시 |
| :--- | :--- | :--- |
| **Interface First** | 구현 전에 인터페이스(ABC/Protocol)를 먼저 정의 | StorageBackend, ModelRunner, QualityMetric |
| **Config-Driven** | 튜닝 가능한 값은 YAML로 외부화, 코드에 하드코딩 금지 | 프롬프트, 임계값, 모델 경로 |
| **Fail-Fast Validation** | 가능한 한 이른 시점에 입력을 검증하여 불필요한 GPU 연산 방지 | InputValidator가 파이프라인 최선두 |
| **Graceful Degradation** | 부분 실패 시 전체 시스템이 죽지 않고 에러를 격리 | Worker OOM → API 정상, QA 실패 → 재추론 |
| **Adapter Pattern** | 개발↔상용 환경 전환 시 코드 변경 최소화 | LocalFS↔S3, SQLite↔PostgreSQL, BackgroundTask↔Celery |
| **Observable** | 모든 추론은 추적 가능하게 (파라미터, 메트릭, 아티팩트 기록) | MLflow 실험 추적 |

---

## 2. 라이선스 준수 (Commercial Compliance)

┌──────────────────┬──────────────────────────────┬──────────────────────────┬─────────────────────────────────┐
│       구분       │             채택             │         라이선스         │              비고               │
├──────────────────┼──────────────────────────────┼──────────────────────────┼─────────────────────────────────┤
│ Main AI Model    │ Kwai-Kolors (VTON)           │ Apache 2.0               │ 🌟 핵심 선택 이유              │
│ Inference        │ Diffusers / PyTorch          │ Apache 2.0 / BSD         │                                 │
│ Backend          │ FastAPI                      │ MIT                      │                                 │
│ Queue / Cache    │ Redis                        │ BSD                      │                                 │
│ Pose Estimation  │ DensePose (Detectron2)       │ Apache 2.0               │                                 │
│ Segmentation     │ SAM 2 (Meta)                 │ Apache 2.0               │                                 │
│ Face Restoration │ CodeFormer                   │ S-Lab (비상업 주의)      │ 상용 대체: GFPGAN(Apache) 검토  │
│ Auth             │ python-jose                  │ MIT                      │                                 │
│ Rate Limit       │ 자체 구현 (Redis Sliding)    │ -                        │                                 │
│ Experiment       │ MLflow                       │ Apache 2.0               │                                 │
└──────────────────┴──────────────────────────────┴──────────────────────────┴─────────────────────────────────┘

> ⚠️ **CodeFormer 라이선스 주의**: S-Lab License는 비상업적 사용만 허용. 상용 배포 시 GFPGAN(Apache 2.0) 또는 RestoreFormer(MIT 확인 필요)로 교체해야 합니다. 설계상 `FaceRestorer` 인터페이스로 추상화하여 교체가 용이하도록 합니다.

---

## 3. 시스템 아키텍처 총괄

```
┌─────────────────────────────────────────────────────────────────┐
│  Frontend (최소 테스트 UI)                                      │
│  Streamlit or 단순 HTML — 이미지 업로드 + 프로그레스 + 결과 표시│
└───────────────────────────┬─────────────────────────────────────┘
                            │ HTTP (REST + SSE)
┌───────────────────────────▼─────────────────────────────────────┐
│  Backend API (FastAPI) — Port 8000              [spec/02]       │
│  ┌────────┐ ┌──────────┐ ┌─────────┐ ┌────────┐ ┌───────────┐ │
│  │ Auth   │ │ Rate     │ │ Job     │ │ SSE    │ │ Storage   │ │
│  │ (JWT)  │ │ Limiter  │ │ Manager │ │ Stream │ │ Adapter   │ │
│  └────────┘ └──────────┘ └─────────┘ └────────┘ └───────────┘ │
│                               │                                 │
│                    Redis (Queue + Pub/Sub + State)               │
└───────────────────────────────┼─────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────┐
│  Inference Worker (별도 프로세스)                 [spec/01]      │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  PipelineOrchestrator (순차 실행, 단계별 progress 발행)   │   │
│  │                                                           │   │
│  │  ① InputValidator     → 입력 검증                        │   │
│  │  ② GarmentRouter      → 의류 카테고리 판별               │   │
│  │  ③ PreProcessor       → DensePose + SAM2 마스킹          │   │
│  │  ④ KolorsVTONRunner   → 메인 추론                        │   │
│  │  ⑤ PostProcessor      → 얼굴 보존 + 업스케일             │   │
│  │  ⑥ QualityChecker     → 품질 평가 + 재추론 판단          │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                                                  │
│  ModelRegistry: 모델 로드/해제/VRAM 관리          [spec/01]      │
└──────────────────────────────┬──────────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────────┐
│  Infrastructure                                                  │
│  ┌────────────┐ ┌─────────┐ ┌───────┐ ┌────────┐ ┌──────────┐ │
│  │ Storage    │ │ Redis   │ │ DB    │ │ MLflow │ │ Docker   │ │
│  │ Local→S3  │ │         │ │ SQLite│ │        │ │ Compose  │ │
│  │           │ │         │ │ →PgSQL│ │        │ │          │ │
│  └────────────┘ └─────────┘ └───────┘ └────────┘ └──────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

---

## 4. 상세 명세서 목록 (Sub-Specifications)

| 파일 | 내용 | 주요 정의 |
| :--- | :--- | :--- |
| **[spec/01_engine_pipeline.md](spec/01_engine_pipeline.md)** | AI 추론 파이프라인 전체 설계 | PipelineOrchestrator, ModelRegistry, 각 Step 인터페이스, VRAM 관리, Worker 생명주기 |
| **[spec/02_api_server.md](spec/02_api_server.md)** | FastAPI 백엔드 설계 | 라우터 구조, Job 생명주기, SSE 스트리밍, 에러 핸들링, Pydantic 스키마 |
| **[spec/03_auth_and_ratelimit.md](spec/03_auth_and_ratelimit.md)** | 인증·인가·과금 설계 | JWT 흐름, 티어 정의, Rate Limiting, Priority Queue, DB 스키마 |
| **[spec/04_storage_and_db.md](spec/04_storage_and_db.md)** | 저장소·DB 설계 | Storage 인터페이스, 파일 경로 규칙, DB 테이블, 마이그레이션 전략 |
| **[spec/05_config_and_infra.md](spec/05_config_and_infra.md)** | 설정·인프라·배포 설계 | YAML 설정 체계, Docker Compose, 환경별 분기, MLflow, 로깅 |
| **[spec/06_test_strategy.md](spec/06_test_strategy.md)** | 테스트 전략 | 단위·통합·E2E 테스트, 테스트 픽스처, 최소 테스트 UI 사양 |

---

## 5. 하드웨어 요구사항

| 구분 | 최소 | 권장 | 비고 |
| :--- | :--- | :--- | :--- |
| GPU | RTX 3060 (12GB) | RTX 4090 / A100 | VRAM 16GB+ 강력 권장 |
| CPU | 8 Cores | 16 Cores+ | 전처리 병렬 처리 |
| RAM | 32GB | 64GB+ | 모델 로딩 + 고해상도 |
| Storage | 100GB NVMe | 500GB+ NVMe | 체크포인트 20GB+ |
| OS | Ubuntu 22.04 | Ubuntu 22.04 | CUDA 12.x |

---

## 6. 프로젝트 디렉토리 구조 (최종)

```
fiti-nextgen/
│
├── spec/                               # 📐 설계 문서
│   ├── 01_engine_pipeline.md
│   ├── 02_api_server.md
│   ├── 03_auth_and_ratelimit.md
│   ├── 04_storage_and_db.md
│   ├── 05_config_and_infra.md
│   └── 06_test_strategy.md
│
├── config/                             # ⚙️ 설정 파일 (YAML)
│   ├── app.yaml                        #   앱 전역 설정
│   ├── models.yaml                     #   모델 경로·파라미터
│   ├── prompts.yaml                    #   프롬프트 템플릿
│   ├── validation.yaml                 #   입력 검증 임계값
│   └── qa.yaml                         #   QA 메트릭 임계값
│
├── engine/                             # 🧠 AI 추론 엔진
│   ├── __init__.py
│   ├── worker.py                       #   Worker 메인 루프
│   ├── registry.py                     #   ModelRegistry (모델 로드/해제)
│   ├── orchestrator.py                 #   PipelineOrchestrator (순차 실행)
│   ├── interfaces.py                   #   모든 Step의 ABC 정의
│   ├── steps/
│   │   ├── __init__.py
│   │   ├── input_validator.py          #   ① 입력 검증
│   │   ├── garment_router.py           #   ② 의류 분류
│   │   ├── preprocessor.py             #   ③ DensePose + SAM2
│   │   ├── kolors_runner.py            #   ④ Kolors-VTON 추론
│   │   ├── postprocessor.py            #   ⑤ 얼굴 보존 + 업스케일
│   │   └── quality_checker.py          #   ⑥ QA 평가
│   ├── prompt/
│   │   └── prompt_engine.py            #   프롬프트 빌더
│   └── tracking/
│       └── experiment_logger.py        #   MLflow 연동
│
├── api/                                # 🌐 FastAPI 백엔드
│   ├── __init__.py
│   ├── main.py                         #   앱 팩토리 + 미들웨어
│   ├── dependencies.py                 #   공통 의존성 (Redis, Storage, DB)
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── tryon.py                    #   POST /tryon, GET /tryon/{id}/result
│   │   ├── stream.py                   #   GET /tryon/{id}/stream (SSE)
│   │   ├── auth.py                     #   POST /auth/register, /login, /refresh
│   │   ├── admin.py                    #   GET /admin/jobs, /admin/stats
│   │   └── health.py                   #   GET /health
│   ├── auth/
│   │   ├── __init__.py
│   │   ├── jwt_handler.py              #   토큰 발급·검증
│   │   ├── rate_limiter.py             #   Sliding Window
│   │   └── auth_dependencies.py        #   get_current_user, check_rate_limit
│   ├── storage/
│   │   ├── __init__.py
│   │   ├── base.py                     #   StorageBackend ABC
│   │   ├── local_storage.py
│   │   └── s3_storage.py
│   ├── db/
│   │   ├── __init__.py
│   │   ├── base.py                     #   DB 세션 관리
│   │   ├── models.py                   #   SQLAlchemy ORM 모델
│   │   └── repositories.py            #   데이터 접근 계층
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── tryon.py                    #   피팅 요청/응답 스키마
│   │   ├── auth.py                     #   인증 스키마
│   │   ├── common.py                   #   공통 에러·페이지네이션
│   │   └── events.py                   #   SSE 이벤트 스키마
│   └── errors/
│       ├── __init__.py
│       └── handlers.py                 #   전역 에러 핸들러
│
├── test_ui/                            # 🧪 최소 테스트 UI (Streamlit)
│   └── app.py                          #   이미지 업로드 + 결과 확인
│
├── tests/                              # ✅ 테스트
│   ├── conftest.py                     #   공통 픽스처
│   ├── unit/
│   │   ├── test_input_validator.py
│   │   ├── test_garment_router.py
│   │   ├── test_prompt_engine.py
│   │   ├── test_quality_checker.py
│   │   ├── test_rate_limiter.py
│   │   └── test_jwt_handler.py
│   ├── integration/
│   │   ├── test_job_lifecycle.py
│   │   ├── test_sse_stream.py
│   │   └── test_storage_adapters.py
│   └── e2e/
│       └── test_full_pipeline.py
│
├── docker/
│   ├── Dockerfile.api
│   ├── Dockerfile.worker
│   └── Dockerfile.testui
├── docker-compose.yml
├── docker-compose.dev.yml              # 개발 전용 오버라이드
│
├── data/                               # 런타임 데이터 (git-ignored)
│   ├── uploads/
│   ├── results/
│   ├── cache/
│   └── db/
├── models/                             # 모델 체크포인트 (git-ignored)
│
├── pyproject.toml                      # Python 패키지 관리
├── .env.example                        # 환경변수 템플릿
└── README.md
```

---

## 7. 구현 로드맵 (Implementation Roadmap)

### Phase 1: 뼈대 — 프로세스 분리 + 파이프라인 인터페이스

목표: API↔Worker가 Redis로 통신하고, 파이프라인이 더미 데이터로 E2E 동작하는 상태.

- [ ] Docker Compose 환경 (API + Worker + Redis)
- [ ] `engine/interfaces.py` — 모든 Step ABC 정의
- [ ] `engine/orchestrator.py` — PipelineOrchestrator (더미 Step으로 동작 확인)
- [ ] `engine/worker.py` — Redis Queue 수신 + Orchestrator 호출
- [ ] `api/routers/tryon.py` — Job 발행 + 결과 조회
- [ ] `api/routers/stream.py` — SSE 스트리밍
- [ ] `api/storage/local_storage.py` — 로컬 파일 저장
- [ ] `test_ui/app.py` — Streamlit 테스트 UI
- [ ] E2E: 이미지 업로드 → 더미 추론 → SSE 진행률 → 결과 반환

### Phase 2: 엔진 구현 — 실제 AI 모델 통합

- [ ] `engine/registry.py` — ModelRegistry (VRAM 관리)
- [ ] `engine/steps/input_validator.py` — 입력 검증 구현
- [ ] `engine/steps/garment_router.py` — 의류 분류 구현
- [ ] `engine/steps/preprocessor.py` — DensePose + SAM2
- [ ] `engine/steps/kolors_runner.py` — Kolors-VTON 추론
- [ ] `engine/steps/postprocessor.py` — 얼굴 보존 (GFPGAN)
- [ ] `engine/steps/quality_checker.py` — QA 메트릭
- [ ] `engine/prompt/prompt_engine.py` — 프롬프트 빌더
- [ ] `engine/tracking/experiment_logger.py` — MLflow 연동

### Phase 3: 백엔드 완성 — 인증·과금·관리

- [ ] `api/auth/*` — JWT + Rate Limiting
- [ ] `api/db/*` — SQLAlchemy 모델 + Repository
- [ ] `api/routers/admin.py` — 관리자 API
- [ ] Priority Queue 분리
- [ ] 에러 핸들링 체계 (`api/errors/`)

### Phase 4: 상용화 가속 (On-Premise 기반)

- [ ] TensorRT 전환 + QA 비교 검증
- [ ] PostgreSQL 전환 (Self-hosted)
- [ ] 프론트엔드 고도화 (Next.js)

---

## 8. 다음 세션 시작 가이드

1. 본 파일로 전체 구조를 파악합니다.
2. 구현할 모듈의 상세 명세(`spec/01~06`)를 읽습니다.
3. Phase 1 체크리스트 순서대로 구현을 시작합니다.
4. 각 파일의 인터페이스(ABC)를 먼저 작성한 뒤, 구현체를 채웁니다.
