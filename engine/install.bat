@echo off
echo [1/4] pip 업그레이드 및 PyTorch 설치 (CUDA 12.8)
py -m pip install --upgrade pip
py -m pip install typing-extensions --upgrade
py -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128

echo [2/4] 기본 패키지 설치
py -m pip install fastapi==0.115.0 "uvicorn[standard]==0.30.6" python-multipart==0.0.12
py -m pip install opencv-python==4.10.0.84
py -m pip install diffusers==0.30.3 transformers==4.44.2 accelerate==0.34.2 safetensors==0.4.4
py -m pip install tqdm einops omegaconf

echo [3/4] SAM 2 설치
py -m pip install sam2==1.1.0

echo [4/4] DWPose 설치 (controlnet-aux)
py -m pip install controlnet-aux

echo.
echo 설치 완료! 확인:
py -c "import torch; print('PyTorch:', torch.__version__); print('CUDA:', torch.cuda.is_available()); print('GPU:', torch.cuda.get_device_name(0)); print('VRAM:', round(torch.cuda.get_device_properties(0).total_memory/1024**3,1), 'GB')"
pause
