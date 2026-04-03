# 🧠 FITI Next-Gen: Kolors-VTON Virtual Try-On

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE.md)
[![Installation](https://img.shields.io/badge/Setup-Installation-green.svg)](INSTALL.md)
[![Architecture](https://img.shields.io/badge/Architecture-Overview-blue.svg)](ARCHITECTURE.md)

**FITI**는 사용자가 자신의 사진과 의류 사진을 활용하여 가상으로 옷을 입어보고 핏을 확인할 수 있는 **상용화 수준의 AI 가상 피팅 서비스**입니다. 최신 Kolors-VTON 엔진을 기반으로 압도적인 사실감을 선사합니다.

---

## 🌟 프로젝트 핵심 가치

1.  **Hyper-Realistic AI**: 단순 합성을 넘어, 의류의 질감과 인체의 굴곡을 완벽하게 이해하는 최첨단 추론 파이프라인.
2.  **Robust Architecture**: Redis 비동기 큐 기반의 마이크로서비스 구조로 설계되어, 높은 트래픽과 무거운 AI 연산을 안정적으로 처리합니다.
3.  **Security & Privacy**: 사용자의 데이터는 로컬 스토리지와 자체 데이터베이스(PostgreSQL)에서 안전하게 보호되며, 라이선스 오염(CodeFormer 등)을 원천 차단했습니다.
4.  **Premium UX**: 'AI Slop'을 배제한 프리미엄 미니멀리즘 디자인 시스템(Next.js)을 적용하여 앱 같은 사용자 경험을 제공합니다.

---

## 🏗️ 시스템 아키텍처 (Overview)

FITI는 4가지 독립된 레이어로 분리되어 상호작용합니다.

-   **API Server (FastAPI)**: 인증, 과금 제어(Rate Limiting), 작업 큐잉 담당.
-   **Inference Worker (Python)**: GPU 가속 추론 및 VRAM 최적화 제어 담당.
-   **Frontend UI (Next.js)**: 모바일 최적화된 반응형 인터페이스 및 실시간 상태 스트리밍(SSE).
-   **Data Storage**: Redis(Queue/SSE), PostgreSQL(Metadata), Local FS(Storage).

> 상세 아키텍처 및 데이터 흐름은 [ARCHITECTURE.md](ARCHITECTURE.md)를 참조하십시오.

---

## 🤖 멀티에이전트 하네스 (Multi-Agent Harness)

본 프로젝트는 **7인의 독립 전문가 에이전트(Multi-Agent Harness)** 체제에 의해 설계되고 구현되었습니다. 각 에이전트는 서로의 작업물을 비판적으로 감사(Cross-Audit)하여 시스템의 무결성을 담보합니다.

-   🧠 **Orchestrator**: 전체 설계 및 에이전트 간 중재.
-   💻 **Developer**: 클린 코드 및 전략적 주석 기반 구현.
-   ⚙️ **SE**: 인프라 최적화 및 운영 환경 제어.
-   🛡️ **Security**: 시크릿 스캐닝 및 라이선스 감찰.
-   🧪 **AI Scientist**: 추론 품질 튜닝 및 MLOps.
-   🎨 **UX Curator**: 브랜드 감수 및 안티 AI Slop UI.
-   🧪 **QA**: 파괴적 런타임 감사 및 결함 추적.

---

## 🚀 시작하기

설치 및 구동에 관한 상세 내용은 [INSTALL.md](INSTALL.md) 가이드를 따르십시오.

1.  모델 가중치 다운로드 (`./script/download_weights.sh`)
2.  환경 변수 설정 (`.env`)
3.  서비스 기동 (`docker compose up -d --build`)

---

## ⚖️ 라이선스

본 프로젝트는 **Apache License 2.0**을 따릅니다. 상세 내용은 [LICENSE.md](LICENSE.md)를 확인하십시오.
