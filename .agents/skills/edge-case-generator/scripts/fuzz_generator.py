import os

def generate_fuzz_data():
    output_dir = "tests/data/fuzz"
    os.makedirs(output_dir, exist_ok=True)
    
    # 1. 초거대 이미지 (OOM 유발용) 시뮬레이션 - 0바이트 파일 또는 헤더만 있는 파일
    huge_img = os.path.join(output_dir, "too_large.jpg")
    with open(huge_img, "wb") as f:
        f.seek(1024 * 1024 * 50) # 50MB dummy
        f.write(b"\0")
        
    # 2. 손상된 데이터
    corrupt_json = os.path.join(output_dir, "corrupt.json")
    with open(corrupt_json, "w") as f:
        f.write("{ 'job_id': 'broken', [unclosed array] }")

    print("\n### 🧪 Edge-Case Data Generation")
    print(f"[PASS] Fuzzing data generated in {output_dir}")
    print("- huge_img (50MB sparse)")
    print("- corrupt_json (Invalid syntax)")
    print("[INFO] Ready for destructive testing by QA agent.")

if __name__ == "__main__":
    generate_fuzz_data()
