# FITI Engine

AI 기반 가상 피팅(Virtual Try-On) 엔진. 인물 사진과 의류 사진을 입력받아 가상으로 옷을 입힌 합성 결과를 생성한다.

## 파이프라인 구성

엔진은 3단계 순차 파이프라인으로 구성되며, 두 가지 Try-On 방식을 제공한다.

```
[인물 + 의류 이미지]
        │
   Step 1: Segmentation ─── SAM 2 (인물 마스크) + rembg/U2-Net (의류 배경 제거)
        │
   Step 2: Pose Estimation ─── OpenPose (COCO 18-point 포즈 추출)
        │
   Step 3: Virtual Try-On
        ├─ [SD 파이프라인]   SD 1.5 Inpainting + ControlNet + IP-Adapter  ← 권장 (/tryon/sd)
        └─ [OOTD 파이프라인] OOTDiffusion HD                              ← 실험용 (/tryon)
        │
   Post-processing ─── 얼굴 보존 (Haar Cascade) + 원본 해상도 복원
```

---

## 설치된 모델/엔진 상세

### Step 1 — Segmentation (`pipeline/step1_segment.py`)

#### 1-A. SAM 2 (Segment Anything Model 2)

| 항목 | 내용 |
|------|------|
| 역할 | 인물 이미지에서 사람 영역을 분리하는 마스크 생성 |
| 모델 | `sam2.1_hiera_large` (Hiera-Large backbone) |
| 체크포인트 | `models/sam2.1_hiera_large.pt` (~857MB) |
| 입력 | 인물 이미지 (RGB) |
| 출력 | 이진 마스크 (흰=인물, 검=배경) |
| 추론 방식 | 이미지 중앙 좌표를 foreground point로 지정 → multimask 중 최고 score 선택 |
| 디바이스 | CUDA (GPU) / CPU fallback |
| 개발사 | Meta (FAIR) |
| 라이선스 | **Apache 2.0** |
| 상업적 사용 | 가능 |

#### 1-B. rembg + U2-Net

| 항목 | 내용 |
|------|------|
| 역할 | 의류 이미지의 배경을 제거하여 투명(RGBA) 이미지 생성 |
| 모델 | U2-Net (ONNX Runtime으로 실행) |
| 체크포인트 | `~/.u2net/u2net.onnx` (~176MB, 자동 다운로드) |
| 입력 | 의류 이미지 (RGB) |
| 출력 | 배경 제거된 의류 (RGBA) + 이진 마스크 |
| 개발사 | rembg: Daniel Gatis / U2-Net: Xuebin Qin et al. |
| 라이선스 | rembg: **MIT** / U2-Net: **Apache 2.0** |
| 상업적 사용 | 가능 |

---

### Step 2 — Pose Estimation (`pipeline/step2_pose.py`)

#### OpenPose (via controlnet-aux)

| 항목 | 내용 |
|------|------|
| 역할 | 인물의 신체 관절 위치(포즈)를 추출하여 ControlNet 입력으로 사용 |
| 모델 | OpenPose Body Estimation (`lllyasviel/ControlNet` pretrained) |
| 캐시 위치 | `~/.cache/huggingface/` (~400MB) |
| 입력 | 인물 이미지 (RGB) |
| 출력 | COCO 18-point keypoints (정규화 좌표 0~1) + 스켈레톤 시각화 |
| 검출 해상도 | 512px |
| 키포인트 형식 | nose, neck, shoulders, elbows, wrists, hips, knees, ankles, eyes, ears |
| 개발사 | lllyasviel (Lvmin Zhang) / 원본: CMU Perceptual Computing Lab |
| 라이선스 | controlnet-aux: **Apache 2.0** |
| 상업적 사용 | 가능 (단, 원본 CMU OpenPose는 비상업 라이선스이므로 주의 필요) |
| 비고 | 상업적 사용 시 DWPose/RTMPose (Apache 2.0) 대체 권장 |

---

### Step 3-A — SD 파이프라인 (`pipeline/step3_tryon.py`) — 권장

SD 1.5 Inpainting을 기반으로 ControlNet(포즈 가이드)과 IP-Adapter(의류 텍스처 전달)를 결합한 파이프라인.

#### Stable Diffusion 1.5 Inpainting

| 항목 | 내용 |
|------|------|
| 역할 | 의류 마스크 영역을 새로운 옷으로 인페인팅 (재생성) |
| 모델 | `runwayml/stable-diffusion-inpainting` |
| 캐시 위치 | `~/.cache/huggingface/` (~4.2GB) |
| 추론 해상도 | 512x768 (portrait, SD1.5 권장 해상도) |
| 추론 파라미터 | steps=40, guidance_scale=7.5, strength=0.95, seed=42 |
| 정밀도 | float16 (CUDA) / float32 (CPU) |
| 개발사 | RunwayML / Stability AI / CompVis |
| 라이선스 | **CreativeML OpenRAIL-M** |
| 상업적 사용 | 가능 (유해 콘텐츠 생성 등 사용 기반 제한 있음) |

#### ControlNet — OpenPose

| 항목 | 내용 |
|------|------|
| 역할 | 포즈 스켈레톤을 조건으로 사용하여 인물의 자세를 유지하며 의류 생성 |
| 모델 | `lllyasviel/sd-controlnet-openpose` |
| 캐시 위치 | `~/.cache/huggingface/` (~500MB) |
| conditioning scale | 0.85 |
| 개발사 | Lvmin Zhang (Stanford University) |
| 라이선스 | **OpenRAIL-M** |
| 상업적 사용 | 가능 (SD와 동일한 사용 기반 제한) |

#### IP-Adapter

| 항목 | 내용 |
|------|------|
| 역할 | 의류 이미지의 색상, 질감, 패턴을 Diffusion 생성에 반영 |
| 모델 | `h94/IP-Adapter` (`ip-adapter_sd15.bin`) |
| 캐시 위치 | `~/.cache/huggingface/` (~200MB) |
| IP-Adapter scale | 1.3 |
| 개발사 | Hu Ye et al. (Tencent AI Lab) |
| 라이선스 | **Apache 2.0** |
| 상업적 사용 | 가능 |

#### CLIP Vision Encoder

| 항목 | 내용 |
|------|------|
| 역할 | IP-Adapter용 이미지 임베딩 추출 (의류 특징 벡터 생성) |
| 모델 | `h94/IP-Adapter` > `models/image_encoder` (CLIP ViT-L/14 기반) |
| 캐시 위치 | `~/.cache/huggingface/` (~900MB) |
| 개발사 | OpenAI |
| 라이선스 | **MIT** |
| 상업적 사용 | 가능 |

---

### Step 3-B — OOTD 파이프라인 (`pipeline/step3_tryon_ootd.py`) — 실험용

OOTDiffusion 기반의 가상 피팅. 자체 전처리(Human Parsing + OpenPose)를 포함한다.

#### OOTDiffusion

| 항목 | 내용 |
|------|------|
| 역할 | 전용 Virtual Try-On 모델. 인물+의류를 직접 합성 |
| 모델 | OOTDiffusion HD (`ootd_hd/checkpoint-36000`) |
| 체크포인트 위치 | `models/ootd/checkpoints/` (~8GB, 별도 다운로드 필요) |
| 추론 해상도 | 768x1024 (고정) |
| 추론 파라미터 | steps=20, scale=2.0, seed=42 |
| 전처리 | Human Parsing (ONNX) + OpenPose → 의류 마스크 자동 생성 |
| 현재 상태 | **미설치** — `engine/ootd/` 디렉토리 및 체크포인트 없음, `/tryon` 엔드포인트 동작 불가 |
| 개발사 | Yuhao Xu et al. (Xiao-i Research) |
| 라이선스 | **CC BY-NC-SA 4.0 (비상업적 사용만 허용)** |
| 상업적 사용 | **불가** — 상업적 사용 시 별도 라이선스 계약 필요 |
| 비고 | 테스트 완료 후 `engine/ootd/` 및 `engine/models/ootd/` 삭제 권장 |

---

### Post-processing (`server.py`)

#### OpenCV Haar Cascade (얼굴 보존)

| 항목 | 내용 |
|------|------|
| 역할 | 합성 결과에서 원본 얼굴을 감지하여 소프트 마스크로 덮어씌움 |
| 모델 | `haarcascade_frontalface_default.xml` (OpenCV 내장) |
| 방식 | 타원형 마스크 + Gaussian Blur → 원본 얼굴과 합성 결과의 자연스러운 블렌딩 |
| 개발사 | OpenCV.org Foundation (원본: Intel) |
| 라이선스 | **Apache 2.0** |
| 상업적 사용 | 가능 |

---

## API 엔드포인트

| 엔드포인트 | 파이프라인 | 상태 | 설명 |
|-----------|-----------|------|------|
| `POST /tryon` | OOTD | 미작동 (모델 미설치) | OOTDiffusion 기반 피팅 |
| `POST /tryon/sd` | SD 1.5 | **정상** | SD + ControlNet + IP-Adapter 기반 피팅 |

두 엔드포인트 모두 `person`(인물)과 `garment`(의류) 이미지를 `multipart/form-data`로 수신하고, 합성 결과를 `image/png` 바이너리로 반환한다.

---

## 엔진 구성 요약

| 단계       | 모델                    | 역할                           | 상태                  | 라이선스                 | 상업적 사용 |
|:-----------|:------------------------|:-------------------------------|:----------------------|:-------------------------|:------------|
| Step 1-A   | SAM 2 (Hiera-Large)     | 인물 마스크 추출               | 정상                  | Apache 2.0               | O           |
| Step 1-B   | rembg + U2-Net          | 의류 배경 제거                 | 정상                  | MIT / Apache 2.0         | O           |
| Step 2     | OpenPose (controlnet-aux) | 포즈 키포인트 추출           | 정상                  | Apache 2.0               | **주의**    |
| Step 3-A   | SD 1.5 Inpainting       | 의류 영역 인페인팅             | **정상 (권장)**       | CreativeML OpenRAIL-M    | O (제한적)  |
| Step 3-A   | ControlNet (OpenPose)    | 포즈 조건부 생성 가이드        | 정상                  | OpenRAIL-M               | O (제한적)  |
| Step 3-A   | IP-Adapter              | 의류 색상/질감 전달            | 정상                  | Apache 2.0               | O           |
| Step 3-A   | CLIP Vision Encoder      | 의류 이미지 임베딩 추출        | 정상                  | MIT                      | O           |
| Step 3-B   | OOTDiffusion HD          | 전용 가상 피팅 합성            | **미설치 (동작 불가)** | CC BY-NC-SA 4.0          | **X**       |
| Post       | OpenCV Haar Cascade      | 얼굴 감지 및 원본 얼굴 보존    | 정상                  | Apache 2.0               | O           |

> **상업적 사용 시 주의사항:**
> 1. **OOTDiffusion**은 비상업 라이선스(CC BY-NC-SA 4.0)로, 상업적 배포 시 별도 라이선스가 필요하다.
> 2. **OpenPose** 원본(CMU)은 비상업 라이선스이므로, 상업 환경에서는 DWPose/RTMPose (Apache 2.0) 대체를 권장한다.
> 3. **SD 1.5 / ControlNet**은 OpenRAIL-M으로 상업적 사용은 가능하나, 유해 콘텐츠 생성 등 사용 기반 제한이 존재한다.

---

## 기술 스택

| 분류 | 패키지 | 버전 |
|------|--------|------|
| 딥러닝 프레임워크 | PyTorch | 2.5.1 |
| GPU 가속 | CUDA | 12.4 |
| 서버 | FastAPI + uvicorn | 0.115.0 / 0.30.6 |
| Diffusion | diffusers | 0.30.3 |
| 트랜스포머 | transformers | 4.44.2 |
| 세그멘테이션 | sam2 | 1.1.0 |
| 배경 제거 | rembg | 2.0.61 |
| ONNX | onnxruntime-gpu | 1.20.1 |
| 포즈 추정 | controlnet-aux | 0.0.10 |
| 이미지 처리 | OpenCV | 4.10.0 |

---

## 디렉토리 구조

```
engine/
├── server.py                    # FastAPI 서버 (엔드포인트 정의)
├── requirements.txt             # Python 의존성
├── Dockerfile                   # 컨테이너 빌드
├── .env                         # 환경 변수 (HOST, PORT, CORS 등)
├── download_ootd.py             # OOTDiffusion 모델 다운로더
│
├── pipeline/
│   ├── step1_segment.py         # SAM 2 + rembg 세그멘테이션
│   ├── step2_pose.py            # OpenPose 포즈 추정
│   ├── step3_tryon.py           # SD 1.5 + ControlNet + IP-Adapter (권장)
│   └── step3_tryon_ootd.py      # OOTDiffusion (실험용)
│
├── models/
│   └── sam2.1_hiera_large.pt    # SAM 2 체크포인트 (~857MB)
│
├── inputs/                      # 입력 이미지 (person.jpg, garment.jpg)
└── outputs/
    ├── step1_sam/               # 세그멘테이션 결과
    ├── step2_pose/              # 포즈 추정 결과
    └── step3_tryon/             # 합성 결과
```
