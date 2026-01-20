# REFLECT-Rec Evaluation Guide

## Overview

본 가이드는 REFLECT-Rec 뉴로-심볼릭 추천 시스템의 통합 평가 파이프라인 사용법을 설명합니다.

---

## 🚀 Quick Start

### 1. 기본 실험 실행 (시뮬레이션 모드)

실제 추천 모델 없이 테스트:

```bash
cd src
python final_evaluation.py
```

출력:
- 10개 샘플에 대한 상세 로그 (페르소나 → 경로 → 가설 → 리랭킹)
- 전체 성능 리포트 (Hit Rate, Rank 개선)
- 충돌 세션 vs 일반 세션 비교 분석

### 2. 실제 추천 모델과 통합

SASRec/BERT4Rec 예측 파일 사용:

```python
from final_evaluation import NeuroSymbolicEvaluator

evaluator = NeuroSymbolicEvaluator(
    data_path='./data/preprocessed/clothing_heavy_users.parquet',
    model_predictions_path='./data/predictions/sasrec_top100.csv'
    # 필수 컬럼: user_id, item_id, score
)

evaluator.detect_conflict_sessions(min_history=10)

results_df = evaluator.run_experiment(
    n_samples=100,
    top_k=10,
    alpha=1.0,
    verbose=True
)

evaluator.analyze_results(results_df, top_k=10)
```

### 3. Alpha 하이퍼파라미터 최적화

```bash
python alpha_sensitivity_test.py
```

다양한 alpha 값 (0.0 ~ 3.0)에 대해 성능 비교 후 최적값 탐색.

---

## 📊 출력 예시

### Detailed Session Log (첫 10개 샘플)

```
[Session #1] User: A12345XYZ
Conflict Session: ✓ YES
──────────────────────────────────────────────────────────────────────

1️⃣  PERSONA EXTRACTION (Neuro)
   Core Values: {'Practicality': 0.85, 'Ostentation': 0.15, ...}
   Contextual Signals: ['Gift_Giving']

2️⃣  ONTOLOGY PATH DISCOVERY (Symbolic)
   Path 1: Practicality → Gift_Giving → Price_Jump → Ostentation
            (score: 0.850)
   Detected Behaviors: ['Price_Jump']

3️⃣  REFLECTIVE REASONING (LLM)
   Hypothesis: Context_Shift
   w_reflective: 0.780
   Reasoning: 평소 실용성을 중시하는 유저가 선물 구매 맥락에서 고가 아이템을 선택...

4️⃣  RERANKING RESULT
   Rank (Baseline): #45
   Rank (Proposed): #8
   Improvement: ⬆️ +37 positions
```

### Final Evaluation Report

```
======================================================================
FINAL EVALUATION REPORT
======================================================================

[Overall Performance]
  Hit Rate@10 (Baseline):  0.3200
  Hit Rate@10 (Proposed):  0.4800
  Improvement:                  +50.00%

  Avg Rank (Baseline):          28.50
  Avg Rank (Proposed):          15.30
  Rank Improvement:             +13.20

──────────────────────────────────────────────────────────────────────
[Conflict Sessions Analysis] (N=25)
  Hit Rate@10 (Baseline):  0.2400
  Hit Rate@10 (Proposed):  0.5200
  Improvement:                  +116.67%
  Avg w_reflective:             0.720

[Normal Sessions Analysis] (N=75)
  Hit Rate@10 (Baseline):  0.3467
  Hit Rate@10 (Proposed):  0.4667
  Improvement:                  +34.61%
  Avg w_reflective:             0.450

──────────────────────────────────────────────────────────────────────
[Hypothesis Type Analysis]
              w_reflective  rank_improvement  hit_proposed  count
hypothesis_type
Context_Shift        0.752              12.5            35     60
Identity_Shift       0.580               8.2            12     25
Noise                0.120              -1.5             1     15
======================================================================
```

---

## 🔧 핵심 컴포넌트

### ModelPredictorInterface

실제 추천 모델 예측 파일 로더.

**지원 형식:**
- CSV: `user_id, item_id, score`
- Parquet: 동일 스키마

**Fallback 로직:**
- 파일 없으면 자동으로 시뮬레이션 모드 전환
- 타겟 아이템이 Top-100 후보에 없으면 중간 순위에 삽입

### NeuroSymbolicEvaluator

통합 평가 파이프라인.

**주요 메서드:**
1. `detect_conflict_sessions()`: 충돌 세션 사전 감지
2. `run_experiment()`: 전체 파이프라인 실행
3. `analyze_results()`: 성능 분석 및 리포팅

**하이퍼파라미터:**
- `alpha`: 성찰 가중치 영향력 (기본 1.0)
  - `alpha=0.0`: 성찰 비활성화 (베이스라인)
  - `alpha=1.0`: 표준 설정
  - `alpha=2.0`: 성찰 영향력 2배

---

## 📈 실험 설계 권장사항

### 1. 파일럿 실험 (n=10)
- 목적: 파이프라인 동작 확인
- 설정: `verbose=True`, `alpha=1.0`
- 시간: ~5분 (LLM 호출 포함)

### 2. 본 실험 (n=100~500)
- 목적: 통계적 유의성 확보
- 설정: `verbose=False`, alpha 최적값
- 시간: ~30분~2시간

### 3. Alpha 민감도 분석
- 목적: 최적 하이퍼파라미터 탐색
- 범위: `[0.0, 0.5, 1.0, 1.5, 2.0, 3.0]`
- 샘플: n=50 (각 alpha마다)

### 4. Ablation Study
```python
# 성찰 없음 (베이스라인)
results_no_reflection = evaluator.run_experiment(alpha=0.0)

# 페르소나만 (온톨로지 경로 무시)
# → reasoning_engine.py에서 경로 무시 옵션 추가 필요

# 전체 시스템
results_full = evaluator.run_experiment(alpha=1.0)
```

---

## 🛠️ 실제 모델 통합 예시

### SASRec 출력 → REFLECT-Rec 입력

**Step 1: SASRec 예측 저장**

```python
# sasrec_inference.py (별도 구현 필요)
import torch
from sasrec_model import SASRec

model = SASRec.load_from_checkpoint('sasrec.ckpt')
predictions = []

for user_id in test_users:
    scores = model.predict(user_id, candidate_items)
    for item_id, score in zip(candidate_items, scores):
        predictions.append({
            'user_id': user_id,
            'item_id': item_id,
            'score': score.item()
        })

pd.DataFrame(predictions).to_csv('sasrec_top100.csv', index=False)
```

**Step 2: REFLECT-Rec 리랭킹**

```python
evaluator = NeuroSymbolicEvaluator(
    data_path='clothing_heavy_users.parquet',
    model_predictions_path='sasrec_top100.csv'
)

results = evaluator.run_experiment(n_samples=500, alpha=1.2)
```

---

## 📁 출력 파일

실험 실행 후 `./data/results/` 디렉토리에 저장:

1. **evaluation_results.csv**
   - 각 세션별 상세 결과
   - 컬럼: user_id, item_id, hypothesis_type, w_reflective, rank_baseline, rank_proposed, ...

2. **alpha_sensitivity.png**
   - Alpha에 따른 성능 그래프
   - 전체 세션 vs 충돌 세션 비교

3. **alpha_sensitivity_results.csv**
   - 각 alpha별 지표 요약

---

## ⚠️ 주의사항

### LLM API 비용
- 샘플당 2회 LLM 호출 (페르소나 + 추론)
- n=100 샘플 → 약 200회 호출
- GPT-4 기준 예상 비용: ~$5-10

### 실행 시간
- 샘플당 평균 3-5초 (LLM 호출 포함)
- n=100 → 약 5-8분
- n=500 → 약 25-40분

### 데이터 요구사항
- 최소 10개 이상의 리뷰가 있는 헤비 유저 필요
- 충돌 세션 분석을 위해 브랜드 전환 or 가격 변화 필요

---

## 🔬 연구 활용 예시

### 논문 Table 생성

```python
# 다양한 베이스라인과 비교
results_sasrec = evaluate_baseline(model='sasrec', alpha=0.0)
results_bert4rec = evaluate_baseline(model='bert4rec', alpha=0.0)
results_reflect = evaluator.run_experiment(alpha=1.2)

comparison_table = pd.DataFrame({
    'Model': ['SASRec', 'BERT4Rec', 'REFLECT-Rec (Ours)'],
    'HR@10': [
        results_sasrec['hr_proposed'],
        results_bert4rec['hr_proposed'],
        results_reflect['hit_proposed'].mean()
    ],
    'NDCG@10': [...],  # TODO: nDCG 계산 추가
    'Conflict HR@10': [...]
})
```

### 질적 분석용 케이스 추출

```python
# 성찰이 큰 도움이 된 케이스
top_improvements = results_df.nlargest(5, 'rank_improvement')

for _, row in top_improvements.iterrows():
    print(f"User {row['user_id']}: {row['reasoning_logic']}")
```

---

## 📞 문제 해결

### Q: "No module named 'agents.persona_profiler'"
**A:** `src/` 디렉토리에서 실행하세요.

### Q: LLM 호출 실패
**A:** `.env` 파일에 `OPENAI_API_KEY` 설정 확인.

### Q: 경로 탐색 실패 (No path found)
**A:** 정상입니다. 일부 유저는 온톨로지 경로가 없을 수 있으며, 이 경우 `hypothesis='Noise'`, `w_reflective=0.0`으로 처리됩니다.

### Q: 충돌 세션이 0개
**A:** `conflict_detector.py`의 감지 로직 조정 필요. 브랜드 전환 외에 가격 변화 등 추가 지표 구현.

---

## 🎯 다음 단계

1. **nDCG 지표 추가** → `_calculate_ndcg()` 메서드 구현
2. **배치 LLM 호출 최적화** → 비용 절감
3. **온톨로지 자동 확장** → LLM 기반 노드/엣지 생성
4. **실시간 추론 API** → FastAPI 서버 구축

---

**Last Updated:** 2026-01-19
**Author:** REFLECT-Rec Research Team
