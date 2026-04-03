"""
Step 1 -Segmentation

입력:
  inputs/person.jpg   - 인물 이미지
  inputs/garment.jpg  - 의류 이미지 (상품 이미지, 배경 무관)

출력:
  outputs/step1_sam/person_mask.png     - 인물 마스크 (흰=인물, 검=배경)
  outputs/step1_sam/person_masked.png   - 인물만 남긴 이미지 (디버깅용)
  outputs/step1_sam/garment_mask.png    - 의류 마스크
  outputs/step1_sam/garment_clean.png   - 배경 제거된 의류 (RGBA)
"""

import os
import sys
import numpy as np
from PIL import Image
import torch

# ── 경로 설정 ──────────────────────────────────────────────
BASE_DIR  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INPUT_DIR = os.path.join(BASE_DIR, "inputs")
OUT_DIR   = os.path.join(BASE_DIR, "outputs", "step1_sam")
os.makedirs(OUT_DIR, exist_ok=True)

PERSON_PATH  = os.path.join(INPUT_DIR, "person.jpg")
GARMENT_PATH = os.path.join(INPUT_DIR, "garment.jpg")


# ── 유틸 ───────────────────────────────────────────────────
def load_image(path: str) -> Image.Image:
    if not os.path.exists(path):
        print(f"[ERROR] 파일 없음: {path}")
        sys.exit(1)
    return Image.open(path).convert("RGB")


def save_mask(mask_np: np.ndarray, path: str):
    """bool/uint8 numpy 마스크 → PNG 저장 (흰=객체, 검=배경)"""
    mask_img = Image.fromarray((mask_np * 255).astype(np.uint8))
    mask_img.save(path)
    print(f"  저장: {path}")


def apply_mask_to_image(image: Image.Image, mask_np: np.ndarray, path: str):
    """마스크를 원본 이미지에 합성해서 저장 (디버깅용)"""
    img_np   = np.array(image)
    masked   = img_np * mask_np[:, :, None]
    Image.fromarray(masked.astype(np.uint8)).save(path)
    print(f"  저장: {path}")


# ── Step 1-A : SAM 2로 인물 마스크 추출 ───────────────────
def run_sam2_person(person_img: Image.Image) -> np.ndarray:
    print("\n[Step 1-A] SAM 2 -인물 마스크 추출")

    from sam2.build_sam import build_sam2
    from sam2.sam2_image_predictor import SAM2ImagePredictor

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"  device: {device}")

    # sam2_hiera_large 모델 사용 (정확도/속도 균형)
    model_cfg  = "configs/sam2.1/sam2.1_hiera_l.yaml"
    checkpoint = os.path.join(BASE_DIR, "models", "sam2.1_hiera_large.pt")

    if not os.path.exists(checkpoint):
        print(f"  [INFO] 모델 없음 → 자동 다운로드 시도")
        _download_sam2_checkpoint(checkpoint)

    sam2_model = build_sam2(model_cfg, checkpoint, device=device)
    predictor  = SAM2ImagePredictor(sam2_model)

    img_np = np.array(person_img)
    predictor.set_image(img_np)

    # 이미지 중앙 하단을 인물 포인트로 가정 (일반적인 전신 사진 기준)
    h, w = img_np.shape[:2]
    point_coords = np.array([[w // 2, h // 2]])   # 중앙
    point_labels = np.array([1])                   # 1 = foreground

    masks, scores, _ = predictor.predict(
        point_coords=point_coords,
        point_labels=point_labels,
        multimask_output=True,
    )

    # 가장 높은 score 마스크 선택
    best_idx  = np.argmax(scores)
    best_mask = masks[best_idx]  # bool (H, W)

    print(f"  마스크 선택: score={scores[best_idx]:.4f} (총 {len(masks)}개 중)")
    return best_mask.astype(np.uint8)


def _download_sam2_checkpoint(save_path: str):
    """SAM 2 Large 가중치 다운로드"""
    import urllib.request
    url = "https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_large.pt"
    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    print(f"  다운로드 중: {url}")
    urllib.request.urlretrieve(url, save_path, reporthook=_progress)
    print()


def _progress(count, block_size, total_size):
    pct = count * block_size / total_size * 100
    print(f"\r  {min(pct, 100):.1f}%", end="", flush=True)


# ── Step 1-B : rembg로 의류 마스크 추출 ───────────────────
def run_rembg_garment(garment_img: Image.Image):
    print("\n[INFO] [Step 1-B] rembg - 의류 배경 제거 모듈 시작", flush=True)
    from rembg import remove, new_session

    # 명시적 세션 생성 (모델 로딩)
    # [안전장치] 배경 제거 단계에서 GPU 충돌(ONNX Runtime)을 방지하기 위해 CPU 사용 강제
    print("[INFO] [Step 1-B] u2net 모델 로딩 시도 (CPU 모드)...", flush=True)
    try:
        session = new_session("u2net", providers=['CPUExecutionProvider'])
        print("[INFO] [Step 1-B] 모델 로딩 성공", flush=True)
    except Exception as e:
        print(f"[ERROR] [Step 1-B] 모델 로딩 중 치명적 오류: {e}", flush=True)
        print("[INFO] [Step 1-B] 기본 설정으로 재시도 중...", flush=True)
        session = new_session("u2net") # 실패 시 기본값으로 재시도

    # remove()는 RGBA 이미지 반환 (알파 = 의류 마스크)
    print("[INFO] [Step 1-B] 배경 제거 알고리즘 실행 시작...", flush=True)
    result_rgba = remove(garment_img, session=session)            # PIL RGBA
    print("[INFO] [Step 1-B] 배경 제거 알고리즘 실행 완료", flush=True)
    result_np   = np.array(result_rgba)

    alpha    = result_np[:, :, 3]                # 알파 채널
    mask_np  = (alpha > 128).astype(np.uint8)    # 이진 마스크

    print(f"  의류 픽셀: {mask_np.sum():,} / {mask_np.size:,}")
    return result_rgba, mask_np


# ── 메인 ───────────────────────────────────────────────────
def main():
    print("=" * 50)
    print("  Step 1 - Segmentation")
    print("=" * 50)

    person_img  = load_image(PERSON_PATH)
    garment_img = load_image(GARMENT_PATH)
    print(f"  인물 이미지 : {person_img.size}")
    print(f"  의류 이미지 : {garment_img.size}")

    # 1-A: 인물 마스크
    person_mask = run_sam2_person(person_img)
    save_mask(person_mask, os.path.join(OUT_DIR, "person_mask.png"))
    apply_mask_to_image(person_img, person_mask,
                        os.path.join(OUT_DIR, "person_masked.png"))

    # 1-B: 의류 마스크
    garment_clean, garment_mask = run_rembg_garment(garment_img)
    garment_clean.save(os.path.join(OUT_DIR, "garment_clean.png"))
    print(f"  저장: {os.path.join(OUT_DIR, 'garment_clean.png')}")
    save_mask(garment_mask, os.path.join(OUT_DIR, "garment_mask.png"))

    print("\n[완료] Step 1 결과물:")
    for f in sorted(os.listdir(OUT_DIR)):
        fpath = os.path.join(OUT_DIR, f)
        size  = os.path.getsize(fpath)
        print(f"  {f}  ({size:,} bytes)")

    print("\n다음 단계: python pipeline/step2_pose.py")


if __name__ == "__main__":
    main()
