import os
import re

def detect_slop():
    front_dir = "front/components"
    slop_indicators = [
        (r'style=\{\{', "Inline style detected (Avoid if possible)"),
        (r'div.*div.*div.*div', "Deeply nested divs detected (Potential Slop)"),
        (r'className="[^"]*gradient[^"]*"', "Excessive gradients detected"),
    ]
    
    findings = []
    if not os.path.exists(front_dir):
        print("[ERROR] front/components/ not found.")
        return

    for root, _, files in os.walk(front_dir):
        for f in files:
            if f.endswith((".tsx", ".jsx")):
                path = os.path.join(root, f)
                with open(path, 'r') as file:
                    content = file.read()
                    for pattern, msg in slop_indicators:
                        if re.search(pattern, content):
                            findings.append(f"- {f}: {msg}")

    print("\n### 🎨 Anti-AI Slop Lint Report")
    if not findings:
        print("[PASS] UI codebase adheres to Premium Minimalism standards.")
    else:
        print(f"[WARN] {len(findings)} slop indicators found:")
        for find in findings[:10]:
            print(find)

if __name__ == "__main__":
    detect_slop()
