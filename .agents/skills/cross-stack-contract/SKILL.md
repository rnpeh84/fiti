---
name: cross-stack-contract
description: FastAPI(Backend)의 Pydantic 스키마와 Next.js(Frontend)의 TypeScript 인터페이스 간의 타입 동기화 및 인터페이스 계약을 관리합니다. 백엔드-프론트엔드 연동 시 활성화됩니다.
---

# 🛠 Skill: cross-stack-contract (API-UI 타입 동기화)

FITI 프로젝트는 마이크로서비스 지향 구조를 가지며, API 서버와 프론트엔드가 독립적으로 배포됩니다. `cross-stack-contract` 스킬은 백엔드의 데이터 모델 변경이 프론트엔드에 즉시 반영되지 않아 발생하는 '타입 불일치' 문제를 해결합니다.

## 🎯 핵심 책임
- **스키마 추출**: `api/schemas/`에 정의된 Pydantic 모델로부터 TS 인터페이스를 추출합니다.
- **타입 동기화**: `front/types/` 또는 `front/api/` 경로에 백엔드와 일치하는 타입을 생성/업데이트합니다.
- **Breaking Change 감지**: 백엔드 필드 삭제나 타입 변경 시 프론트엔드 코드의 영향도를 분석합니다.

## 🛠 실행 가이드라인
1. 백엔드 스키마 수정 시 `./.venv/bin/python .agents/skills/cross-stack-contract/scripts/type_bridge.py`를 실행하여 TS 인터페이스 초안을 생성합니다.
2. 생성된 인터페이스를 프론트엔드 코드에 반영하여 타입 안정성을 확보합니다.

## 🚫 금지 사항
- 프론트엔드에서 `any` 타입을 사용하는 것을 절대 금지합니다.
- 백엔드 스키마와 무관하게 프론트엔드 단독으로 통신 타입을 임의 정의하지 않습니다.
