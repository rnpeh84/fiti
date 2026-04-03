#!/usr/bin/env bash
# ============================================================
#  FITI Next-Gen V3 — Local Environment Pre-flight Check
#  용도: 로컬 PC에서 상용/개발 환경을 띄우기 전 모든 의존성과 설정 검증
# ============================================================

set -euo pipefail

RED='\033[1;31m'
GREEN='\033[1;32m'
YELLOW='\033[1;33m'
CYAN='\033[1;36m'
MAGENTA='\033[1;35m'
BOLD='\033[1m'
DIM='\033[2m'
RESET='\033[0m'

PASS="${GREEN}PASS${RESET}"
FAIL="${RED}FAIL${RESET}"
WARN="${YELLOW}WARN${RESET}"
SKIP="${DIM}SKIP${RESET}"

TOTAL=0; PASSED=0; FAILED=0; WARNED=0
COL_WIDTH=50

display_width() {
    local str="$1"
    local byte_len char_len wide_count
    byte_len=$(printf '%s' "$str" | LC_ALL=C wc -c)
    char_len=$(printf '%s' "$str" | wc -m)
    wide_count=$(( (byte_len - char_len) / 2 ))
    echo $(( char_len + wide_count ))
}

check() {
    local label="$1"
    local result="$2"
    local detail="${3:-}"

    TOTAL=$((TOTAL + 1))
    case "$result" in
        pass) PASSED=$((PASSED + 1)); status="$PASS" ;;
        fail) FAILED=$((FAILED + 1)); status="$FAIL" ;;
        warn) WARNED=$((WARNED + 1)); status="$WARN" ;;
        skip) status="$SKIP" ;;
    esac

    local dw pad_len padding
    dw=$(display_width "$label")
    pad_len=$(( COL_WIDTH - dw ))
    [ "$pad_len" -lt 1 ] && pad_len=1
    padding=$(printf '%*s' "$pad_len" '')

    if [ -n "$detail" ]; then
        printf "  %s%s [%b]  %s\n" "$label" "$padding" "$status" "$detail"
    else
        printf "  %s%s [%b]\n" "$label" "$padding" "$status"
    fi
}

section() {
    echo -e "\n${BOLD}${CYAN}▶ $1${RESET}"
}

echo -e "${BOLD}${MAGENTA}==============================================================${RESET}"
echo -e "${BOLD}${MAGENTA}  FITI V3 Architecture - Pre-flight Check (On-Premise)       ${RESET}"
echo -e "${BOLD}${MAGENTA}==============================================================${RESET}"

# ── 1. 시스템 및 런타임 ──────────────────────────────────
section "1. 시스템 및 런타임 (System & Runtime)"

if command -v docker &>/dev/null; then
    check "Docker 설치 여부" "pass" "$(docker --version | cut -d, -f1)"
else
    check "Docker 설치 여부" "fail" "Docker가 필요합니다."
fi

if command -v docker-compose &>/dev/null || docker compose version &>/dev/null; then
    check "Docker Compose" "pass" "설치됨"
else
    check "Docker Compose" "fail" "도커 컴포즈가 필요합니다."
fi

if command -v nvidia-smi &>/dev/null; then
    GPU_MEM="$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>/dev/null | head -1)"
    if [ "$GPU_MEM" -ge 12000 ]; then
        check "NVIDIA GPU VRAM (>=12GB)" "pass" "${GPU_MEM}MB"
    else
        check "NVIDIA GPU VRAM (>=12GB)" "warn" "${GPU_MEM}MB (권장 사양 미달)"
    fi
else
    check "NVIDIA GPU" "warn" "nvidia-smi를 찾을 수 없음 (GPU 가속 불가)"
fi

if command -v python3 &>/dev/null; then
    PY_VER="$(python3 --version)"
    check "Python 3 설치" "pass" "$PY_VER"
else
    check "Python 3 설치" "fail" "Python 3가 필요합니다."
fi

if command -v node &>/dev/null; then
    NODE_VER="$(node --version)"
    check "Node.js 설치" "pass" "$NODE_VER"
else
    check "Node.js 설치" "fail" "Node.js가 필요합니다."
fi


# ── 2. 환경 변수 및 설정 파일 ──────────────────────────────────
section "2. 환경 설정 (Config & Env)"

if [ -f ".env" ]; then
    check "루트 .env 파일" "pass" "존재함"
    if grep -q "DATABASE_URL=postgresql" ".env"; then
        check "DB URL (PostgreSQL)" "pass" "PostgreSQL 설정 확인"
    else
        check "DB URL (PostgreSQL)" "warn" "PostgreSQL이 아닌 다른 DB URL 발견"
    fi
    
    if grep -q "JWT_SECRET_KEY" ".env"; then
        check "JWT 시크릿 키" "pass" "설정됨"
    else
        check "JWT 시크릿 키" "fail" "JWT_SECRET_KEY 누락"
    fi
else
    check "루트 .env 파일" "fail" "파일 없음 (.env.example 복사 필요)"
fi

CONFIG_FILES=("app.yaml" "models.yaml" "qa.yaml" "tiers.yaml" "validation.yaml")
for cfg in "${CONFIG_FILES[@]}"; do
    if [ -f "config/$cfg" ]; then
        check "Config: $cfg" "pass" "존재함"
    else
        check "Config: $cfg" "fail" "누락됨"
    fi
done


# ── 3. 모델 가중치 (Weights) ──────────────────────────────────
section "3. 모델 가중치 (AI Weights)"

if [ -d "models/sam2" ] && [ -f "models/sam2/sam2_hiera_large.pt" ]; then
    check "SAM 2 Weights" "pass" "존재함"
else
    check "SAM 2 Weights" "fail" "누락됨 (script/download_weights.sh 실행 필요)"
fi

if [ -d "models/densepose" ] && [ -f "models/densepose/model_final_162be9.pkl" ]; then
    check "DensePose Weights" "pass" "존재함"
else
    check "DensePose Weights" "fail" "누락됨 (script/download_weights.sh 실행 필요)"
fi


# ── 4. 데이터베이스 및 인프라 뼈대 ──────────────────────────────────
section "4. 데이터베이스 및 인프라 (DB & Infra)"

if [ -f "alembic.ini" ] && [ -d "alembic" ]; then
    check "Alembic 마이그레이션 구조" "pass" "설정됨"
else
    check "Alembic 마이그레이션 구조" "fail" "누락됨"
fi

if grep -q "asyncpg" "pyproject.toml" && grep -q "alembic" "pyproject.toml"; then
    check "DB 비동기 드라이버 (asyncpg)" "pass" "pyproject.toml 명시됨"
else
    check "DB 비동기 드라이버 (asyncpg)" "fail" "pyproject.toml 누락"
fi

if grep -q "postgres-data:" "docker-compose.yml"; then
    check "DB 영속성 볼륨 (postgres-data)" "pass" "docker-compose 매핑됨"
else
    check "DB 영속성 볼륨 (postgres-data)" "fail" "docker-compose 누락"
fi


# ── 5. 프론트엔드 무결성 ──────────────────────────────────
section "5. 프론트엔드 (Frontend)"

if [ -d "front/node_modules" ]; then
    check "npm 패키지 (node_modules)" "pass" "설치됨"
else
    check "npm 패키지 (node_modules)" "fail" "미설치 (cd front && npm install 필요)"
fi

if [ -d "front/.next" ]; then
    check "Next.js 프로덕션 빌드 캐시" "pass" "존재함"
else
    check "Next.js 프로덕션 빌드 캐시" "warn" "빌드 내역 없음 (npm run build 권장)"
fi


# ── 6. 포트 충돌 검사 ──────────────────────────────────
section "6. 네트워크 포트 충돌 검사 (Ports)"

check_port_open() {
    local port=$1
    local name=$2
    if command -v lsof &>/dev/null; then
        if lsof -i :"$port" -sTCP:LISTEN -t >/dev/null ; then
            check "포트 $port ($name)" "fail" "이미 사용 중 (충돌 위험)"
        else
            check "포트 $port ($name)" "pass" "사용 가능"
        fi
    else
        check "포트 $port ($name)" "skip" "lsof 명령 없음"
    fi
}

check_port_open 8000 "FastAPI"
check_port_open 3000 "Next.js"
check_port_open 6379 "Redis"
check_port_open 5432 "PostgreSQL"


echo -e "\n${BOLD}==============================================================${RESET}"
if [ "$FAILED" -gt 0 ]; then
    echo -e "  ${RED}${BOLD}🚨 검증 실패: ${FAILED}개의 치명적인 항목(FAIL)을 먼저 해결하십시오.${RESET}"
    exit 1
elif [ "$WARNED" -gt 0 ]; then
    echo -e "  ${YELLOW}${BOLD}⚠️ 검증 통과 (경고 있음): ${WARNED}개의 경고(WARN)가 있지만 실행 가능합니다.${RESET}"
    exit 0
else
    echo -e "  ${GREEN}${BOLD}✅ 완벽 통과: 모든 시스템이 로컬 구동(Production Ready) 상태입니다.${RESET}"
    exit 0
fi
echo -e "${BOLD}==============================================================${RESET}\n"
