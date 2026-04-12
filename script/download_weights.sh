#!/bin/bash
# [용도]
# AI 파이프라인 구동에 필요한 모든 모델 가중치(Weights)를 로컬로 다운로드합니다.
#
# [업데이트: 2026-04-05] 
# - Kolors-VTON 및 GFPGAN 다운로드 로직 추가.
# - 추론 시 자동 다운로드 방지를 위한 로컬 파일 완결성 확보.

set -e

MODELS_DIR="./models"
mkdir -p "${MODELS_DIR}/densepose"
mkdir -p "${MODELS_DIR}/sam2"
mkdir -p "${MODELS_DIR}/gfpgan"
mkdir -p "${MODELS_DIR}/kolors-vton"

echo "[INFO] Starting weights download..."

# 1. SAM 2 (Hiera Large)
SAM2_URL="https://dl.fbaipublicfiles.com/segment_anything_2/072824/sam2_hiera_large.pt"
SAM2_FILE="${MODELS_DIR}/sam2/sam2_hiera_large.pt"

if [ ! -f "$SAM2_FILE" ]; then
    echo "[INFO] Downloading SAM 2 Hiera Large model..."
    wget -q --show-progress "$SAM2_URL" -O "$SAM2_FILE"
else
    echo "[INFO] SAM 2 model already exists. Skipping."
fi

# 2. DensePose (Detectron2)
DENSEPOSE_URL="https://dl.fbaipublicfiles.com/densepose/densepose_rcnn_R_50_FPN_s1x/165712039/model_final_162be9.pkl"
DENSEPOSE_FILE="${MODELS_DIR}/densepose/model_final_162be9.pkl"

if [ ! -f "$DENSEPOSE_FILE" ]; then
    echo "[INFO] Downloading DensePose model..."
    wget -q --show-progress "$DENSEPOSE_URL" -O "$DENSEPOSE_FILE"
else
    echo "[INFO] DensePose model already exists. Skipping."
fi

# 3. GFPGAN (Face Restorer)
GFPGAN_URL="https://github.com/TencentARC/GFPGAN/releases/download/v1.3.0/GFPGANv1.3.pth"
GFPGAN_FILE="${MODELS_DIR}/gfpgan/GFPGANv1.3.pth"

if [ ! -f "$GFPGAN_FILE" ]; then
    echo "[INFO] Downloading GFPGAN v1.3 model..."
    wget -q --show-progress "$GFPGAN_URL" -O "$GFPGAN_FILE"
else
    echo "[INFO] GFPGAN model already exists. Skipping."
fi

# 🚀 [2026-04-05] New: Kolors Python Module 소스 확보
echo "[INFO] Checking Kolors python module source..."
if [ ! -d "./kolors" ]; then
    echo "[INFO] Cloning Kolors source code from GitHub..."
    git clone https://github.com/Kwai-Kolors/Kolors.git temp_kolors_repo
    mv temp_kolors_repo/kolors ./kolors
    rm -rf temp_kolors_repo
    echo "[INFO] Kolors python module successfully integrated."
else
    echo "[INFO] Kolors python module already exists. Skipping."
fi

# 4. Kolors Base Model (추론에 필수적인 가중치들)
echo "[INFO] Checking Kolors Base weights..."
if [ ! -d "${MODELS_DIR}/kolors/unet" ]; then
    hf download Kwai-Kolors/Kolors \
        --local-dir "${MODELS_DIR}/kolors" \
        #--local-dir-use-symlinks False \
        --max-workers 8
fi

# 5. Kolors-VTON (Space 로직 및 특수 가중치)
echo "[INFO] Checking Kolors-VTON (Space)..."
if [ ! -f "${MODELS_DIR}/kolors-vton/app.py" ]; then
    hf download Kwai-Kolors/Kolors-Virtual-Try-On \
        --repo-type space \
        --local-dir "${MODELS_DIR}/kolors-vton" \
        #--local-dir-use-symlinks False \
        #--max-workers 8
else
    echo "[INFO] Kolors-VTON weights already exist. Skipping."
fi

echo "[INFO] All required weights have been successfully downloaded or verified."
