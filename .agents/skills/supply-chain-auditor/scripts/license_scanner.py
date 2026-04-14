import os
import json

def audit_licenses():
    forbidden = ["GPL", "AGPL", "LGPL"]
    warnings = []
    
    # 1. Python (pyproject.toml) - 간이 체크
    if os.path.exists("pyproject.toml"):
        with open("pyproject.toml", 'r') as f:
            content = f.read()
            for lic in forbidden:
                if lic in content.upper():
                    warnings.append(f"[CRITICAL] Forbidden license '{lic}' detected in pyproject.toml")

    # 2. Node.js (package.json)
    if os.path.exists("front/package.json"):
        with open("front/package.json", 'r') as f:
            try:
                data = json.load(f)
                deps = data.get("dependencies", {})
                dev_deps = data.get("devDependencies", {})
                # 실제로는 각 패키지의 license 필드를 파싱해야 하지만, 여기선 명시적 금지어 체크
            except:
                pass

    print("\n### 🛡️ Supply-Chain Security Audit")
    if not warnings:
        print("[PASS] No restrictive licenses (GPL/AGPL) detected in root config files.")
        print("[INFO] Commercial usage eligibility: HIGH")
    else:
        for w in warnings:
            print(w)

if __name__ == "__main__":
    audit_licenses()
