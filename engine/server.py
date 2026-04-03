# -*- coding: utf-8 -*-
"""
Fiti Engine - FastAPI Server

POST /tryon
  - person  : 인물 이미지 (multipart file)
  - garment : 의류 이미지 (multipart file)
  -> PNG 바이너리 반환 (합성 결과)

실행:
  cd fiti-engine/engine
  python server.py
"""

import io
import os
import sys
import time

import cv2
import numpy as np
import torch
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from PIL import Image, ImageFilter
import uvicorn

BASE_DIR  = os.path.dirname(os.path.abspath(__file__))
INPUT_DIR = os.path.join(BASE_DIR, "inputs")
STEP1_OUT = os.path.join(BASE_DIR, "outputs", "step1_sam")
STEP2_OUT = os.path.join(BASE_DIR, "outputs", "step2_pose")
STEP3_OUT = os.path.join(BASE_DIR, "outputs", "step3_tryon")

# pipeline 모듈을 import 할 수 있도록 경로 추가
sys.path.insert(0, os.path.join(BASE_DIR, "pipeline"))

# 환경 변수 로드
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")

app = FastAPI(title="Fiti Engine")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 모든 도메인 허용
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _open_image(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGB")


def _fit_to_original(result: Image.Image, orig_w: int, orig_h: int,
                      person_fill_ratio: float = 0.70) -> Image.Image:
    if result.size == (orig_w, orig_h):
        return result

    person_h = int(result.height * person_fill_ratio)
    cropped  = result.crop((0, 0, result.width, person_h))

    scale = max(orig_w / cropped.width, orig_h / cropped.height)
    new_w = int(cropped.width  * scale)
    new_h = int(cropped.height * scale)
    scaled = cropped.resize((new_w, new_h), Image.LANCZOS)

    x = (new_w - orig_w) // 2
    y = 0
    final = scaled.crop((x, y, x + orig_w, y + orig_h))

    if final.size != (orig_w, orig_h):
        canvas = Image.new("RGB", (orig_w, orig_h), (255, 255, 255))
        canvas.paste(final, (0, 0))
        return canvas

    return final


def _preserve_face(original: Image.Image, result: Image.Image) -> Image.Image:
    orig_np   = np.array(original)
    result_np = np.array(result)

    gray = cv2.cvtColor(orig_np, cv2.COLOR_RGB2GRAY)
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    face_cascade = cv2.CascadeClassifier(cascade_path)
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4)

    if len(faces) == 0:
        return result

    h_img, w_img = orig_np.shape[:2]
    mask = np.zeros((h_img, w_img), dtype=np.float32)

    for (x, y, w, h) in faces:
        cx, cy = x + w // 2, y + h // 2
        rx = int(w * 0.65)
        ry = int(h * 0.85)
        cv2.ellipse(mask, (cx, cy - int(h * 0.1)), (rx, ry), 0, 0, 360, 1.0, -1)

    blur_r = int(min(w_img, h_img) * 0.04) | 1
    mask = cv2.GaussianBlur(mask, (blur_r, blur_r), 0)
    mask_3d = mask[:, :, np.newaxis]

    composited = (orig_np * mask_3d + result_np * (1.0 - mask_3d)).astype(np.uint8)
    return Image.fromarray(composited)


@app.post("/tryon")
async def tryon(
    person: UploadFile = File(...),
    garment: UploadFile = File(...),
):
    print("\n" + "="*60, flush=True)
    print("[INFO] [Step 0] 가상 피팅 요청 수신", flush=True)
    os.makedirs(INPUT_DIR, exist_ok=True)
    os.makedirs(STEP1_OUT, exist_ok=True)
    os.makedirs(STEP3_OUT, exist_ok=True)

    person_img  = _open_image(await person.read())
    garment_img = _open_image(await garment.read())
    
    max_size = 1280
    if max(person_img.size) > max_size:
        person_img.thumbnail((max_size, max_size), Image.LANCZOS)
        print(f"[WARN] 인물 이미지 리사이징 완료: {person_img.size}", flush=True)

    person_img.save(os.path.join(INPUT_DIR, "person.jpg"))
    garment_img.save(os.path.join(INPUT_DIR, "garment.jpg"))

    print("[INFO] [Step 1] 의류 배경 제거 모듈(step1_segment) 임포트 시도...", flush=True)
    try:
        from step1_segment import run_rembg_garment
        print("[INFO] [Step 1] 모듈 임포트 성공", flush=True)
    except Exception as e:
        print(f"[ERROR] [Step 1] 임포트 중 치명적 오류: {e}", flush=True)
        raise HTTPException(500, f"step1 import 실패: {e}")

    print("[INFO] [Step 1] 실제 함수(run_rembg_garment) 실행 시작...", flush=True)
    garment_clean, _ = run_rembg_garment(garment_img)
    garment_clean.save(os.path.join(STEP1_OUT, "garment_clean.png"))
    print("[INFO] [Step 1] 작업 완료", flush=True)

    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    print("[INFO] [Step 3] 가상 피팅 모듈(step3_tryon_ootd) 임포트 시도...", flush=True)
    try:
        from step3_tryon_ootd import (
            OOTD_H,
            OOTD_W,
            fit_person_to_canvas,
            load_image_rgb,
            run_ootd,
            run_preprocessing,
        )
        print("[INFO] [Step 3] 모듈 임포트 성공", flush=True)
    except Exception as e:
        print(f"[ERROR] [Step 3] 임포트 중 치명적 오류: {e}", flush=True)
        raise HTTPException(500, f"step3 import 실패: {e}")

    print(f"[INFO] 인물 캔버스 맞춤 중... (Fill Ratio=0.70)", flush=True)
    person_canvas = fit_person_to_canvas(person_img, OOTD_W, OOTD_H, person_fill_ratio=0.70)
    garment_rgb   = load_image_rgb(
        os.path.join(STEP1_OUT, "garment_clean.png"), (OOTD_W, OOTD_H)
    )

    print("[INFO] 전처리(마스크 생성) 중...", flush=True)
    mask, masked_person = run_preprocessing(person_canvas)
    
    print("[INFO] AI 합성 엔진 구동 중 (메모리 집약 단계)...", flush=True)
    images = run_ootd(
        person_canvas, garment_rgb, mask, masked_person,
        n_samples=1, n_steps=30, scale=2.0, seed=42,
    )

    print("[INFO] 얼굴 보존 및 후처리 중...", flush=True)
    final = _preserve_face(person_canvas, images[0])

    orig_w, orig_h = person_img.size
    final = _fit_to_original(final, orig_w, orig_h)

    result_path = os.path.join(STEP3_OUT, "result.png")
    final.save(result_path)
    print("[INFO] [모든 단계 완료] 결과물 저장 성공!", flush=True)
    print("="*60 + "\n", flush=True)

    buf = io.BytesIO()
    final.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png")


@app.post("/tryon/sd")
async def tryon_sd(
    person: UploadFile = File(...),
    garment: UploadFile = File(...),
):
    start_time = time.time()
    print("\n" + "="*60, flush=True)
    print(f"[INFO] [Step 0] SD 가상 피팅 요청 수신 (시작 시간: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(start_time))})", flush=True)
    for d in [INPUT_DIR, STEP1_OUT, STEP2_OUT, STEP3_OUT]:
        os.makedirs(d, exist_ok=True)

    person_img  = _open_image(await person.read())
    garment_img = _open_image(await garment.read())

    person_img.save(os.path.join(INPUT_DIR, "person.jpg"))
    garment_img.save(os.path.join(INPUT_DIR, "garment.jpg"))

    try:
        from step1_segment import run_sam2_person, run_rembg_garment, save_mask
    except ImportError as e:
        raise HTTPException(500, f"step1 import 실패: {e}")

    person_mask_np = run_sam2_person(person_img)
    save_mask(person_mask_np, os.path.join(STEP1_OUT, "person_mask.png"))

    garment_clean, _ = run_rembg_garment(garment_img)
    garment_clean.save(os.path.join(STEP1_OUT, "garment_clean.png"))

    try:
        from step2_pose import run_openpose, candidate_to_keypoints
    except ImportError as e:
        raise HTTPException(500, f"step2 import 실패: {e}")

    import json
    pose_vis, candidate, subset = run_openpose(person_img)
    img_w, img_h = person_img.size
    persons = candidate_to_keypoints(candidate, subset, img_w, img_h)

    with open(os.path.join(STEP2_OUT, "pose_keypoints.json"), "w") as f:
        json.dump({"image_size": {"width": img_w, "height": img_h}, "persons": persons}, f)

    if isinstance(pose_vis, Image.Image):
        pose_vis.save(os.path.join(STEP2_OUT, "pose_vis.png"))
    else:
        Image.fromarray(pose_vis).save(os.path.join(STEP2_OUT, "pose_vis.png"))

    try:
        from step3_tryon import (
            load_required_files,
            prepare_inputs,
            load_pipeline,
            run_tryon,
            composite_result,
        )
    except ImportError as e:
        raise HTTPException(500, f"step3_tryon import 실패: {e}")

    files        = load_required_files()
    person_sd, mask_sd, pose_sd, garment_sd, person_img_rgb, person_alpha, orig_size, pad_info = prepare_inputs(files)
    pipe         = load_pipeline()
    result_sd    = run_tryon(pipe, person_sd, mask_sd, pose_sd, garment_sd)

    orig_w, orig_h = orig_size
    ox, oy, nw, nh = pad_info

    result_crop = result_sd.crop((ox, oy, ox + nw, oy + nh))
    result_full = result_crop.resize((orig_w, orig_h), Image.LANCZOS)

    clothing_mask = Image.open(os.path.join(STEP3_OUT, "clothing_mask.png")).convert("L")
    clothing_mask = clothing_mask.resize((orig_w, orig_h), Image.NEAREST)

    from PIL import ImageFilter as _IF
    mask_comp = clothing_mask.point(lambda v: 255 if v > 127 else 0)
    mask_comp = mask_comp.filter(_IF.GaussianBlur(radius=2))

    person_base = person_img_rgb.convert("RGB").resize((orig_w, orig_h), Image.LANCZOS)

    final = Image.composite(result_full, person_base, mask_comp)
    final.save(os.path.join(STEP3_OUT, "result_sd.png"))

    buf = io.BytesIO()
    final.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png")


if __name__ == "__main__":
    print("\n" + "="*50)
    print("FITI Engine - CUDA Check")
    if torch.cuda.is_available():
        print(f"CUDA Available (v{torch.version.cuda})")
        print(f"Device: {torch.cuda.get_device_name(0)}")
        print(f"GPU Count: {torch.cuda.device_count()}")
    else:
        print("CUDA Not Available (CPU Mode)")
    print("="*50 + "\n")
    
    uvicorn.run(app, host=HOST, port=PORT, reload=False)
