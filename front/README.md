# Fiti — Virtual Try-On System

Next.js 프론트엔드 + Python 추론 백엔드로 구성된 의류 가상 피팅 시스템입니다.

---

## 아키텍처 개요

```
[Next.js UI]
  인물 이미지 + 의류 이미지 업로드
        ↓ HTTP (multipart)
[FastAPI Python 서버]
  Step 1. SAM 2    → 인물/의류 마스크 추출
  Step 2. DWPose   → 인물 포즈 키포인트 추출
  Step 3. Stable Diffusion  → 마스크 + 포즈 기반 합성
        ↓
  결과 이미지 반환
        ↓
[Next.js UI]
  결과 표시
```

---

## 파이프라인 설계 원칙

각 단계는 독립적으로 실행되며, 입출력을 파일로 저장합니다.
이를 통해 특정 단계만 재실행하거나 중간 결과를 직접 확인할 수 있습니다.

```
inputs/
  person.jpg          ← 인물 원본
  garment.jpg         ← 의류 원본

outputs/
  step1_sam/
    person_mask.png   ← SAM 2 세그멘테이션 마스크
    garment_mask.png
  step2_pose/
    pose_keypoints.json  ← DWPose 키포인트 (COCO 포맷)
    pose_vis.png         ← 시각화 이미지 (디버깅용)
  step3_tryon/
    result.png        ← 최종 합성 이미지
```

### 각 단계 입출력 명세

| 단계 | 입력 | 출력 |
|------|------|------|
| Step 1 — SAM 2 Segmentation | `person.jpg`, `garment.jpg` | `person_mask.png`, `garment_mask.png` |
| Step 2 — DWPose Estimation | `person.jpg` | `pose_keypoints.json`, `pose_vis.png` |
| Step 3 — CatVTON Diffusion | `person.jpg`, `garment.jpg`, `person_mask.png`, `pose_keypoints.json` | `result.png` |

---

## 사용 모델 (전부 Apache 2.0 — 상업적 사용 가능)

| 역할 | 모델 | 라이선스 |
|------|------|----------|
| Segmentation | SAM 2 (Meta) | Apache 2.0 |
| Pose Estimation | DWPose | Apache 2.0 |
| Diffusion | Stable Diffusion | CreativeML Open RAIL-M (상업적 사용 가능) |

---

## 실행 환경

- GPU: NVIDIA RTX 5070 Ti (12GB VRAM)
- CUDA: 12.8+
- Python: 3.10+
- Node.js: 프론트엔드 (Next.js)

> RTX 5070 Ti (Blackwell)는 PyTorch nightly 또는 CUDA 12.8 기반 빌드 필요.
> 환경 세팅 시 torch nightly 설치 권장.

---

## 개발 진행 기록

`history/` 폴더에 날짜별(YYYYMMDD.md)로 작업 내용을 기록합니다.
