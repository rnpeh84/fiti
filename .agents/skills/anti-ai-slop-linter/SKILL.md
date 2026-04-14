---
name: anti-ai-slop-linter
description: UI 코드 내 'AI Slop'(영혼 없는 화려한 템플릿) 요소를 탐지하고 프리미엄 미니멀리즘(Apple/Toss 스타일) 아이덴티티를 유지하도록 교정합니다. UI 디자인 및 구현 시 활성화됩니다.
---

# 🎨 Skill: anti-ai-slop-linter (안티 AI 슬롭 린터)

FITI 프로젝트의 브랜드 가치인 '프리미엄 절제미'를 코드로 강제하고 AI 특유의 인위적인 디자인 패턴을 제거하는 스킬입니다.

## 🎯 핵심 책임
- **디자인 패턴 검수**: 과도한 그라데이션, 부자연스러운 애니메이션, 복잡한 레이아웃 등 'AI Slop' 징후를 탐색합니다.
- **미니멀리즘 교정**: Apple/Toss 스타일의 깔끔한 타이포그래피와 여백 활용을 권장합니다.
- **Adaptive UX 감사**: 모바일 파지법(Bottom Thumb Zone)과 데스크톱 브랜드 사이드바의 조화를 검사합니다.

## 🛠 실행 가이드라인
1. 프론트엔드 작업 완료 전 `./.venv/bin/python .agents/skills/anti-ai-slop-linter/scripts/slop_detector.py`를 실행하여 디자인 결함을 스캔합니다.
2. 검출된 AI Slop 요소를 미니멀리즘 원칙에 따라 리팩토링합니다.

## 🚫 금지 사항
- AI가 생성한 화려하지만 사용성이 떨어지는 템플릿을 그대로 수용하지 마십시오.
- 정보 과부하를 유발하는 복잡한 UI 구조를 방치하지 마십시오.
