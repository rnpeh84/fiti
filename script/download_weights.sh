#!/bin/bash
# [용도]
# AI 파이프라인(SAM 2, DensePose 등) 구동에 필요한 무거운 모델 가중치(Weights) 파일들을 
# 로컬의 models/ 디렉토리에 한 번만 다운로드 받기 위한 유틸리티 스크립트.
#
# [기능]
# - 파일 존재 여부 확인 후 누락된 파일만 다운로드 (멱등성 보장)
# - wget을 이용한 다운로드 및 진행 상태 표시

set -e

MODELS_DIR="./models"
mkdir -p "${MODELS_DIR}/densepose"
mkdir -p "${MODELS_DIR}/sam2"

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

# 2. DensePose (Detectron2 - R_50_FPN_s1x)
DENSEPOSE_URL="https://dl.fbaipublicfiles.com/densepose/densepose_rcnn_R_50_FPN_s1x/165712039/model_final_162be9.pkl"
DENSEPOSE_FILE="${MODELS_DIR}/densepose/model_final_162be9.pkl"

if [ ! -f "$DENSEPOSE_FILE" ]; then
    echo "[INFO] Downloading DensePose model..."
    wget -q --show-progress "$DENSEPOSE_URL" -O "$DENSEPOSE_FILE"
else
    echo "[INFO] DensePose model already exists. Skipping."
fi

echo "[INFO] All required weights have been successfully downloaded or verified."
