---
name: quality-benchmarker
description: AI 추론 결과물에 대해 SSIM, LPIPS, FID 등 정량적 지표를 자동 측정하여 품질 개선 여부를 객관적으로 증명합니다. 추론 엔진 업데이트 및 모델 튜닝 시 활성화됩니다.
---

# 🧪 Skill: quality-benchmarker (AI 품질 벤치마커)

"눈으로 보기에 좋다"는 주관적 평가를 넘어, AI 추론 품질을 데이터로 증명하는 지능 모듈입니다.

## 🎯 핵심 책임
- **정량 지표 측정**: 원본 이미지와 결과물 간의 SSIM(구조적 유사도), LPIPS(지각적 유사도) 점수를 계산합니다.
- **품질 임계값 관리**: 상용 서비스 수준의 품질 기준(Gold Standard)을 정의하고, 이를 충족하지 못할 경우 'Fail' 사인을 보냅니다.
- **비교 분석**: 모델 파라미터 변경 전후의 품질 변화를 리포트합니다.

## 🛠 실행 가이드라인
1. 추론 테스트 완료 후 `./.venv/bin/python .agents/skills/quality-benchmarker/scripts/quality_calc.py`를 실행하여 정량적 품질을 리포트합니다.
2. SSIM/PSNR 점수가 임계치 미달 시 모델 파라미터를 재조정합니다.

## 🚫 금지 사항
- 정량적 지표 없이 주관적인 판단만으로 품질 'Pass'를 선언하지 마십시오.
- Artifact(이미지 깨짐)가 명백한 결과물을 무시하지 마십시오.
