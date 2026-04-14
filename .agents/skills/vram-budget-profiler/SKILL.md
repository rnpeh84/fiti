---
name: vram-budget-profiler
description: AI 추론 파이프라인의 각 단계별 VRAM 실사용량을 측정하고 OOM(Out of Memory)을 예측하여 모델 적재/해제 전략을 최적화합니다. 추론 엔진 구성 및 리소스 관리 시 활성화됩니다.
---

# ⚙️ Skill: vram-budget-profiler (VRAM 예산 프로파일러)

단일 GPU 환경(VRAM 12GB 권장)에서 여러 고중량 모델(SAM2, Kolors, DensePose)을 효율적으로 운용하기 위한 리소스 관리 스킬입니다.

## 🎯 핵심 책임
- **실시간 측정**: 추론 파이프라인의 각 단계(`PipelineStep`)별로 GPU 메모리 점유율을 모니터링합니다.
- **OOM 예측**: 다음 단계 모델 적재 시 가용 VRAM이 부족할지 사전 예측하여 `release_all()` 또는 LRU 교체 로직을 제안합니다.
- **설정 최적화**: `config/models.yaml`의 `estimated_vram_mb` 값을 실제 측정치 기반으로 현실화합니다.

## 🛠 실행 가이드라인
1. 모델 최적화 작업 중 `./.venv/bin/python .agents/skills/vram-budget-profiler/scripts/vram_analyzer.py`를 실행하여 실제 VRAM 사용 패턴을 분석합니다.
2. 분석 결과를 바탕으로 `models.yaml` 설정을 튜닝합니다.

## 🚫 금지 사항
- VRAM 여유 공간 확인 없이 고중량 모델을 동시에 적재하지 마십시오.
- `torch.cuda.empty_cache()` 호출을 누락하여 파편화된 메모리가 남게 하지 마십시오.
