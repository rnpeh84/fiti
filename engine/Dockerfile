# NVIDIA CUDA 베이스 이미지 사용 (GPU 가속을 위해 필요)
FROM nvidia/cuda:12.8.0-runtime-ubuntu22.04

# 시스템 의존성 설치 (OpenCV, Healthcheck용 curl, venv, cuDNN, TensorRT 포함)
RUN apt-get update && apt-get install -y \
    python3.10 \
    python3-pip \
    python3-venv \
    libgl1-mesa-glx \
    libglib2.0-0 \
    curl \
    # cuDNN 및 TensorRT 관련 의존성 (버전 호환성 주의)
    libcudnn9-cuda-12 \
    libnvinfer10 \
    libnvinfer-plugin10 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app


# 가상 환경 생성 및 PATH 설정
RUN python3 -m venv /app/venv
ENV PATH="/app/venv/bin:$PATH"

# Python 종속성 설치 (가상 환경 내)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# 소스 코드 복사
COPY . .

# FastAPI 서버 실행
EXPOSE 8000
CMD ["python", "server.py"]
