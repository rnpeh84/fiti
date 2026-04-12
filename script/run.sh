#!/bin/bash
# ============================================================
#  FITI Next-Gen V3 서비스 관리 스크립트
#  Usage: ./script/run.sh [start|stop|restart|logs] [docker|native]
# ============================================================

COMMAND=$1
MODE=${2:-native} # 기본값은 native
DOCKER_COMPOSE_FILE="docker-compose.yml"
DOCKER_DEV_FILE="docker-compose.dev.yml"

# 스크립트를 어디서 실행하든 프로젝트 루트로 이동하여 실행
cd "$(dirname "$0")/.."

# ─── 유틸 함수 ───────────────────────────────────────────────
function run_preflight_check() {
    echo "[INFO] 구동 환경 및 의존성 검증 중..."
    ./script/check.sh || { echo "[ERROR] Pre-flight check 실패. 시작을 중단합니다."; exit 1; }
}

function wait_for_url() {
    local URL=$1
    local NAME=$2
    local MAX_RETRIES=15
    local RETRY_COUNT=0

    echo -n "[WAIT] $NAME 서비스 응답 대기 중 ($URL)..."
    until curl -s -f "$URL" > /dev/null 2>&1; do
        if [ $RETRY_COUNT -eq $MAX_RETRIES ]; then
            echo -e "\n[ERROR] $NAME 응답 없음! 로그를 확인하세요."
            return 1
        fi
        echo -n "."
        sleep 2
        RETRY_COUNT=$((RETRY_COUNT+1))
    done
    echo -e "\n[OK] $NAME 정상 구동 확인!"
    return 0
}

# ─── Docker (컨테이너) 구동 함수 ──────────────────────────────
function start_docker() {
    echo "[START] [Docker] FITI V3 서비스를 시작합니다..."
    
    run_preflight_check
    
    docker compose -f $DOCKER_COMPOSE_FILE -f $DOCKER_DEV_FILE up -d --build
    
    wait_for_url "http://localhost:8000/health" "API 서버(8000)"
    wait_for_url "http://localhost:3000" "Next.js 프론트엔드(3000)" || echo "[WARN] 프론트엔드는 수동으로 띄워야 할 수 있습니다."
}

function stop_docker() {
    echo "[STOP] [Docker] FITI V3 서비스를 중지합니다..."
    docker compose -f $DOCKER_COMPOSE_FILE -f $DOCKER_DEV_FILE down
}

# ─── Native (로컬 호스트) 구동 함수 ───────────────────────────
function start_native() {
    echo "[START] [Native] FITI V3 서비스를 시작합니다..."

    run_preflight_check

    # 1. 인프라 (Redis, PostgreSQL) 도커로 먼저 띄우기
    echo "[INFO] 인프라(Redis, DB) 백그라운드 구동..."
    if ! docker compose up -d redis db; then
        echo "[ERROR] 인프라(Docker) 구동 실패! Docker 엔진 상태를 확인하세요."
        exit 1
    fi
    sleep 3 # DB 초기화 대기

    # 2. 파이썬 가상환경 세팅 및 의존성 설치
    if [ ! -d ".venv" ]; then
        echo "[INFO] 루트 가상 환경(.venv) 생성 및 패키지 설치 중..."
        python3 -m venv .venv
        ./.venv/bin/pip install --upgrade pip
        ./.venv/bin/pip install -e ".[api,engine]"
    fi

    # 3. API 서버 시작 (백그라운드)
    echo "[INFO] API 서버(Port: 8000) 실행 중..."
    ./.venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8000 > api.log 2>&1 &
    API_PID=$!
    echo $API_PID > .api.pid
    
    if ! wait_for_url "http://localhost:8000/health" "API 서버(Native)"; then
        cat api.log
        stop_native
        exit 1
    fi

    # 4. Engine Worker 시작 (백그라운드)
    echo "[INFO] AI 추론 Worker 실행 중..."
    ./.venv/bin/python -m engine.worker > worker.log 2>&1 &
    WORKER_PID=$!
    echo $WORKER_PID > .worker.pid
    echo "[OK] AI Worker 정상 구동 (로그: worker.log)"

    # 5. 프론트엔드 시작 (Next.js)
    echo "[INFO] Next.js 프론트엔드 실행 중..."
    cd front
    if [ ! -d "node_modules" ]; then
        npm install
    fi
    npm run dev > ../front.log 2>&1 &
    FRONT_PID=$!
    echo $FRONT_PID > ../.front.pid
    cd ..

    if wait_for_url "http://localhost:3000" "프론트엔드(Native)"; then
        echo -e "\n[SUCCESS] 모든 서비스가 로컬에서 구동되었습니다!"
        echo "> 웹 접속: http://localhost:3000"
        echo "> API 문서: http://localhost:8000/docs"
    else
        cat front.log
        stop_native
        exit 1
    fi
}

function stop_native() {
    echo "[STOP] [Native] FITI V3 서비스를 중지합니다..."
    
    # PID 기반 프로세스 종료
    for svc in api worker front; do
        if [ -f ".$svc.pid" ]; then
            PID=$(cat ".$svc.pid")
            kill $PID 2>/dev/null && echo "[OK] $svc 프로세스(PID: $PID) 종료 완료"
            rm ".$svc.pid"
        fi
    done

    # 포트 기반 강제 정리 (좀비 프로세스 방지)
    echo "[INFO] 포트 8000, 3000 점유 프로세스 강제 정리 중..."
    if command -v fuser &>/dev/null; then
        fuser -k 8000/tcp 3000/tcp 2>/dev/null || true
    elif command -v lsof &>/dev/null; then
        lsof -ti :8000,3000 | xargs kill -9 2>/dev/null || true
    fi

    # 인프라 도커 컨테이너 중지
    echo "[INFO] 인프라(Redis, DB) 도커 컨테이너 중지 중..."
    docker compose stop redis db
    echo "[SUCCESS] 종료 완료."
}

# ─── 메인 로직 ──────────────────────────────────────────────
case "$COMMAND" in
    start)
        if [ "$MODE" == "docker" ]; then start_docker; else start_native; fi
        ;;
    stop)
        if [ "$MODE" == "docker" ]; then stop_docker; else stop_native; fi
        ;;
    restart)
        if [ "$MODE" == "docker" ]; then 
            stop_docker; start_docker 
        else 
            stop_native; start_native 
        fi
        ;;
    logs)
        if [ "$MODE" == "docker" ]; then 
            docker compose logs -f api worker testui
        else 
            tail -f api.log worker.log front.log
        fi
        ;;
    *)
        echo "사용법: $0 {start|stop|restart|logs} [docker|native]"
        echo "예시: ./script/run.sh start docker"
        exit 1
        ;;
esac

exit 0
