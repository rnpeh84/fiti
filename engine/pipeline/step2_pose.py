# -*- coding: utf-8 -*-
"""
Step 2 - Pose Estimation (OpenPose via controlnet_aux)

input:
  inputs/person.jpg

output:
  outputs/step2_pose/pose_keypoints.json  - keypoints (COCO 18 format, normalized 0~1)
  outputs/step2_pose/pose_vis.png         - openpose visualization
  outputs/step2_pose/pose_overlay.png     - skeleton overlaid on original (debug)
"""

import os
import sys
import json
import numpy as np
from PIL import Image

BASE_DIR    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INPUT_DIR   = os.path.join(BASE_DIR, "inputs")
OUT_DIR     = os.path.join(BASE_DIR, "outputs", "step2_pose")
os.makedirs(OUT_DIR, exist_ok=True)

PERSON_PATH = os.path.join(INPUT_DIR, "person.jpg")

KEYPOINT_NAMES = [
    "nose", "neck",
    "right_shoulder", "right_elbow", "right_wrist",
    "left_shoulder",  "left_elbow",  "left_wrist",
    "right_hip",      "right_knee",  "right_ankle",
    "left_hip",       "left_knee",   "left_ankle",
    "right_eye", "left_eye",
    "right_ear", "left_ear",
]

SKELETON = [
    (0,1),(1,2),(2,3),(3,4),
    (1,5),(5,6),(6,7),
    (1,8),(8,9),(9,10),
    (1,11),(11,12),(12,13),
    (0,14),(14,16),
    (0,15),(15,17),
]


def load_image(path):
    if not os.path.exists(path):
        print("[ERROR] file not found:", path)
        sys.exit(1)
    return Image.open(path).convert("RGB")


def run_openpose(person_img: Image.Image):
    print("\n[Step 2] OpenPose (controlnet_aux)")
    from controlnet_aux import OpenposeDetector

    detector = OpenposeDetector.from_pretrained("lllyasviel/ControlNet")

    # include_body=True, include_hand=False, include_face=False
    # return_pil=True -> PIL image
    # also get raw pose data
    pose_result = detector(
        person_img,
        detect_resolution=512,
        image_resolution=max(person_img.size),
        include_body=True,
        include_hand=False,
        include_face=False,
        return_pil=True,
    )

    # get raw keypoints - returns (candidate, subset) tuple
    candidate, subset = detector.body_estimation(np.array(person_img))

    return pose_result, candidate, subset


def candidate_to_keypoints(candidate, subset, img_w, img_h):
    persons = []
    if subset is None or len(subset) == 0:
        return persons
    for person_row in subset:
        keypoints = {}
        for kp_idx, name in enumerate(KEYPOINT_NAMES):
            cand_idx = int(person_row[kp_idx])
            if cand_idx == -1:
                keypoints[name] = {"x": None, "y": None, "score": 0.0}
            else:
                x     = float(candidate[cand_idx][0]) / img_w
                y     = float(candidate[cand_idx][1]) / img_h
                score = float(candidate[cand_idx][2])
                keypoints[name] = {"x": x, "y": y, "score": score}
        persons.append(keypoints)
    return persons


def draw_skeleton(person_img: Image.Image, candidate, subset):
    import cv2
    img_np = np.array(person_img).copy()

    if candidate is None or subset is None or len(subset) == 0:
        print("  [WARN] no keypoints")
        return Image.fromarray(img_np)

    colors = [
        (255,0,0),(255,85,0),(255,170,0),(255,255,0),
        (170,255,0),(85,255,0),(0,255,0),(0,255,85),
        (0,255,170),(0,255,255),(0,170,255),(0,85,255),
        (0,0,255),(85,0,255),(170,0,255),(255,0,255),
        (255,0,170),(255,0,85),
    ]

    for person_row in subset:
        for kp_idx in range(18):
            cand_idx = int(person_row[kp_idx])
            if cand_idx == -1:
                continue
            x = int(candidate[cand_idx][0])
            y = int(candidate[cand_idx][1])
            cv2.circle(img_np, (x, y), 6, colors[kp_idx], -1)
        for (a, b) in SKELETON:
            ia, ib = int(person_row[a]), int(person_row[b])
            if ia == -1 or ib == -1:
                continue
            xa, ya = int(candidate[ia][0]), int(candidate[ia][1])
            xb, yb = int(candidate[ib][0]), int(candidate[ib][1])
            cv2.line(img_np, (xa, ya), (xb, yb), (255,255,255), 2)

    return Image.fromarray(img_np)


def main():
    print("=" * 50)
    print("  Step 2 - Pose Estimation")
    print("=" * 50)

    person_img = load_image(PERSON_PATH)
    img_w, img_h = person_img.size
    print(f"  person image: {person_img.size}")

    pose_vis, candidate, subset = run_openpose(person_img)

    # keypoints -> json
    persons = candidate_to_keypoints(candidate, subset, img_w, img_h)
    n_persons  = len(persons)
    print(f"  detected persons: {n_persons}")
    for i, p in enumerate(persons):
        detected = sum(1 for v in p.values() if v["x"] is not None)
        print(f"    person {i}: {detected}/18 keypoints")

    json_path = os.path.join(OUT_DIR, "pose_keypoints.json")
    with open(json_path, "w") as f:
        json.dump({"image_size": {"width": img_w, "height": img_h}, "persons": persons}, f, indent=2)
    print(f"  saved: {json_path}")

    # pose visualization (openpose style)
    vis_path = os.path.join(OUT_DIR, "pose_vis.png")
    if isinstance(pose_vis, Image.Image):
        pose_vis.save(vis_path)
    else:
        Image.fromarray(pose_vis).save(vis_path)
    print(f"  saved: {vis_path}")

    # overlay on original
    overlay = draw_skeleton(person_img, candidate, subset)
    overlay_path = os.path.join(OUT_DIR, "pose_overlay.png")
    overlay.save(overlay_path)
    print(f"  saved: {overlay_path}")

    print("\n[done] Step 2 outputs:")
    for f in sorted(os.listdir(OUT_DIR)):
        fpath = os.path.join(OUT_DIR, f)
        print(f"  {f}  ({os.path.getsize(fpath):,} bytes)")

    print("\nnext: python pipeline/step3_tryon.py")


if __name__ == "__main__":
    main()
