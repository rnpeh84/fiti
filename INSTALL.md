# ⚙️ FITI Installation & Operations Guide

본 문서는 FITI(Virtual Try-On) 프로젝트를 로컬 및 서버 환경에 구축하고 운영하기 위한 상세 지침을 제공합니다.

---

## 💻 1. 하드웨어 요구사항 (Hardware Requirements)

AI 추론 성능과 안정성을 위해 다음 사양 이상의 환경을 권장합니다.

- **GPU**: NVIDIA GPU (Pascal 아키텍처 이상, VRAM 12GB 이상 필권장)
  - *Note*: 12GB 미만 환경에서도 `ModelRegistry`의 자원 회수 기능을 통해 구동은 가능하나, 추론 속도가 현저히 저하될 수 있습니다.
- **RAM**: 16GB 이상
- **Storage**: 50GB 이상의 여유 공간 (모델 가중치 포함)
- **OS**: Linux (Ubuntu 22.04+ 권장) 또는 Windows (WSL2 필수)

---

## 🚀 2. 빠른 시작 (Quick Start - Docker)

가장 권장되는 구동 방식은 Docker Compose를 이용한 마이크로서비스 오케스트레이션입니다.

### 2.1 모델 가중치 준비 (Weights Download)
AI 추론 파이프라인에 필요한 모델 가중치를 다운로드합니다. 호스트 머신에 `wget`이 설치되어 있어야 합니다.

```bash
chmod +x script/download_weights.sh
./script/download_weights.sh
```

### 2.2 환경 변수 설정
`.env.example`을 복사하여 실 운영 환경에 맞는 비밀값을 설정합니다.

```bash
cp .env.example .env
```
- `JWT_SECRET_KEY`: 강력한 난수로 변경.
- `DATABASE_URL`: PostgreSQL 연동 시 수정.
- `REDIS_URL`: Redis 호스트 정보 확인.

### 2.3 서비스 기동
```bash
# 개발 모드(핫 리로드 포함)로 기동
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
```

---

## 🛠 3. 로컬 개발 환경 구축 (Native Installation)

디버깅이나 개발을 위해 개별 서비스를 직접 구동해야 할 경우입니다.

### 3.1 공통 인프라 기동 (Redis, DB)
로컬 구동 시에도 Redis와 PostgreSQL은 도커를 통해 기동하는 것이 편리합니다.
```bash
docker compose up -d redis db
```

### 3.2 API 서버 (`api/`)
```bash
# 가상 환경 생성 및 진입
python -m venv .venv
source .venv/bin/activate

# 의존성 설치
pip install .[api]

# 서버 실행
uvicorn api.main:app --reload --port 8000
```

### 3.3 Inference Worker (`engine/`)
```bash
# 별도의 가상 환경 또는 세션 권장
pip install .[engine]

# 워크 실행
python engine/worker.py
```

### 3.4 Frontend (`front/`)
```bash
cd front
npm install
npm run dev
```

---

## 🔍 4. 트러블슈팅 (Troubleshooting)

- **GPU 인식 실패**: `nvidia-smi` 명령어로 드라이버 상태를 확인하고, `docker-compose.yml`의 `deploy.resources.reservations.devices` 설정이 올바른지 확인하십시오.
- **VRAM 부족 (OOM)**: `config/models.yaml`에서 모델 설정을 조정하거나, `engine/worker.py` 로그에서 `release_all()` 호출 여부를 확인하십시오.
- **Redis 연결 오류**: `REDIS_URL` 환경 변수와 컨테이너 네트워크 이름을 대조하십시오.

---

## 📝 운영 지침
- 로그 관리: `docker compose logs -f [service_name]`을 통해 실시간 모니터링을 수행하십시오.
- 보안 패치: 주기적으로 `pip list --outdated`를 확인하여 보안 취약점이 발견된 패키지를 업데이트하십시오.
