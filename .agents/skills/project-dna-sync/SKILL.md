---
name: project-dna-sync
description: 프로젝트의 명세(spec/), 에이전트 지침(agent/), 메모리(memory/), 산출물(deliverables/) 간의 데이터 정합성을 실시간으로 감시하고 동기화합니다. 거시적 변경 시 영향도를 분석할 때 활성화됩니다.
---

# 🧠 Project DNA Synchronizer

이 스킬은 프로젝트의 모든 핵심 문서가 하나의 '유전적 일관성'을 유지하도록 보장하는 Orchestrator 전용 지능 모듈입니다.

## 📋 핵심 워크플로우

1. **변경 영향도 분석 (Impact Analysis)**
   - `spec/`의 명세가 변경될 경우, 연관된 `agent/`의 지침과 `README.md`를 즉시 검색합니다.
   - `grep_search`를 사용하여 변경된 인터페이스나 아키텍처를 참조하는 모든 파일을 식별합니다.

2. **기억 및 산출물 전파 (Propagation)**
   - 작업 완료 시 `deliverables/`에 기록된 내용이 프로젝트의 장기 기억(`memory/memory.md`)에 반영되어야 하는지 판단합니다.
   - 새로운 '지혜'가 발견되면 `memory/`를 업데이트하여 다음 세션의 멱등성을 보장합니다.

3. **정합성 체크 (Consistency Check)**
   - 에이전트 간의 핸드오프 시, 인계받는 에이전트의 지침(`agent/*.md`)과 산출물(`deliverables/*.md`) 간의 괴리가 있는지 검사합니다.

## 🛠 실행 가이드라인 (Workflow)
1. 아키텍처나 명세 변경 시 반드시 `./.venv/bin/python .agents/skills/project-dna-sync/scripts/dna_validator.py`를 실행하여 동기화 상태를 확인합니다.
2. 리포트의 [WARN] 항목이 발견되면 해당 에이전트 지침이나 메모리를 즉시 업데이트합니다.

## 🚫 금지 사항
- 명세(`spec/`)와 다른 구현 지침을 에이전트에게 전달하지 마십시오.
- 산출물 기록 없이 메모리를 업데이트하지 마십시오.
