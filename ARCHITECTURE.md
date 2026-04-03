# 🏗️ FITI System Architecture

FITI 프로젝트의 기술적 아키텍처와 데이터 흐름을 상세히 설명합니다.

---

## 1. 하이레벨 아키텍처 다이어그램

```mermaid
graph TD
    User([User Client]) <--> Front[Next.js Frontend]
    Front <--> API[FastAPI API Server]
    API <--> Redis[(Redis Queue / Pub-Sub)]
    Redis <--> Worker[Inference Worker]
    Worker <--> GPU[NVIDIA GPU / CUDA]
    API <--> DB[(PostgreSQL)]
    API <--> FS[(Local Storage)]
    Worker <--> FS
```

---

## 2. 주요 구성 요소 상세

### 2.1 API Server (FastAPI)
- **역할**: 인증/인가 및 비즈니스 로직 처리.
- **핵심 기술**: 
  - JWT 기반 보안 인증.
  - Redis Sorted Set을 활용한 Sliding Window Rate Limiting.
  - SQLAlchemy 비동기 엔진을 통한 PostgreSQL 연동.
  - Chunk 기반 스트리밍 파일 업로드/다운로드.

### 2.2 Inference Worker (Python)
- **역할**: 무거운 AI 연산 수행 및 GPU 자원 관리.
- **핵심 기술**:
  - **ModelRegistry**: LRU 알고리즘 기반 모델 로드/언로드 (VRAM 12GB 보호).
  - **PipelineOrchestrator**: 단계별 에러 처리 및 복구(Retry) 로직.
  - **Inference Steps**:
    1. `InputValidator`: 입력 이미지 무결성 및 해상도 검증.
    2. `Preprocessor`: DensePose, SAM2를 이용한 인체 및 의류 마스킹.
    3. `KolorsRunner`: 메인 가상 피팅 추론.
    4. `Postprocessor`: GFPGAN 기반의 얼굴 복원 및 선명도 향상.

### 2.3 Frontend (Next.js)
- **역할**: 프리미엄 사용자 경험 제공 및 실시간 상태 모니터링.
- **핵심 기술**:
  - Tailwind CSS 4 기반의 Adaptive Identity UI.
  - Zustand 전역 상태 관리.
  - EventSource(SSE)를 통한 백엔드 작업 진행률 실시간 표시.

---

## 3. 데이터 흐름 (Data Flow)

1.  **업로드**: 사용자가 이미지를 업로드하면 API 서버가 이를 Local FS에 스트리밍 저장하고 DB에 `PENDING` 상태의 작업을 생성합니다.
2.  **큐잉**: API 서버는 작업 ID를 Redis 큐에 푸시합니다.
3.  **추론**: Worker가 큐에서 작업을 꺼내어 GPU 추론을 수행하며, 진행 상황을 Redis Pub/Sub을 통해 실시간 발행합니다.
4.  **스트리밍**: Frontend는 SSE(Server-Sent Events)를 통해 Redis의 진행 상황을 즉시 수신하여 화면에 표시합니다.
5.  **완료**: 추론이 끝나면 Worker가 결과를 파일로 저장하고 DB 상태를 `SUCCESS`로 업데이트합니다.

---

## 4. 방어적 설계 (Defensive Design)

- **장애 격리**: Worker의 AI 엔진이 멈춰도 API 서버는 독립적으로 동작하며, Redis 큐에 작업을 쌓아둡니다.
- **VRAM 보호**: 한꺼번에 많은 모델을 올리지 않고, 필요한 시점에만 동적으로 메모리에 적재합니다.
- **무상태성**: API 서버는 언제든 수평 확장이 가능한 Stateless 구조를 유지합니다.
