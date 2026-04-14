import os
import re
import sys

def scan_dna():
    spec_dir = "spec"
    agent_dir = "agent"
    memory_file = "memory/memory.md"
    
    if not os.path.exists(spec_dir):
        print("[ERROR] spec/ directory not found.")
        return

    # 1. spec/ 에서 핵심 키워드(대문자 용어 등) 추출
    keywords = set()
    for root, _, files in os.walk(spec_dir):
        for f in files:
            if f.endswith(".md"):
                with open(os.path.join(root, f), 'r') as file:
                    content = file.read()
                    # 예: [Term], **Term**, # Term 등에서 키워드 추출 (간이)
                    found = re.findall(r'\*\*([a-zA-Z0-9_\s]{3,})\*\*', content)
                    keywords.update([k.strip() for k in found])

    print(f"[INFO] Extracted {len(keywords)} core DNA keywords from spec/.")

    # 2. agent/ 및 memory/ 에서 해당 키워드 존재 여부 확인
    missing = []
    for kw in keywords:
        found_in_agent = False
        for af in os.listdir(agent_dir):
            if af.endswith(".md"):
                with open(os.path.join(agent_dir, af), 'r') as f:
                    if kw in f.read():
                        found_in_agent = True
                        break
        
        found_in_memory = False
        if os.path.exists(memory_file):
            with open(memory_file, 'r') as f:
                if kw in f.read():
                    found_in_memory = True
        
        if not found_in_agent or not found_in_memory:
            missing.append({
                "keyword": kw,
                "in_agent": found_in_agent,
                "in_memory": found_in_memory
            })

    # 3. 리포트 출력
    print("\n### 🧬 DNA Sync Report")
    if not missing:
        print("[PASS] All spec keywords are synchronized across agents and memory.")
    else:
        print(f"[WARN] {len(missing)} keywords are potentially out of sync.")
        for m in missing[:10]: # 상위 10개만 출력
            status = []
            if not m["in_agent"]: status.append("Agent 지침 누락")
            if not m["in_memory"]: status.append("장기 기억 누락")
            print(f"- '{m['keyword']}': {' & '.join(status)}")
        if len(missing) > 10:
            print(f"... and {len(missing)-10} more.")

if __name__ == "__main__":
    scan_dna()
