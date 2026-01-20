import pandas as pd
import numpy as np
import os
from tqdm import tqdm
from agents.persona_profiler import SemanticPersonaProfiler
from utils.graph_builder import PsychologicalGraphBuilder
from agents.reasoning_engine import ReflectiveReasoningEngine
from utils.conflict_detector import ConflictDetector

class ModelPredictorInterface:
    """
    실제 추천 모델 예측 점수 로더 (SASRec/BERT4Rec 등)

    파일 형식 요구사항:
    - 필수 컬럼: user_id, item_id, score
    - 선택 컬럼: rank (미리 정렬된 경우)
    - 포맷: CSV 또는 Parquet

    예시 데이터:
        user_id,item_id,score,rank
        A123,B001,0.95,1
        A123,B002,0.87,2
        A123,B003,0.82,3
        ...
    """

    def __init__(self, predictions_path=None, use_dask=False):
        """
        Args:
            predictions_path: 모델 예측 파일 경로 (CSV/Parquet)
            use_dask: 대용량 파일(>1GB) 처리 시 Dask 사용 여부
        """
        self.predictions_path = predictions_path
        self.predictions_df = None
        self.use_dask = use_dask
        self.is_simulation_mode = True

        if predictions_path and os.path.exists(predictions_path):
            self._load_predictions()
        else:
            if predictions_path:
                print(f"[ModelPredictor] ⚠️  경고: 파일을 찾을 수 없음: {predictions_path}")
            print(f"[ModelPredictor] ℹ️  시뮬레이션 모드로 전환 (랜덤 점수 생성)")
            print(f"[ModelPredictor] ⚠️  주의: 학술적 검증을 위해 실제 모델 점수 사용을 권장합니다.")

    def _load_predictions(self):
        """예측 파일 로드 및 검증"""
        try:
            print(f"[ModelPredictor] 📂 실제 모델 예측 로드 중: {self.predictions_path}")

            # 파일 크기 확인
            file_size_mb = os.path.getsize(self.predictions_path) / (1024 * 1024)
            print(f"[ModelPredictor] 파일 크기: {file_size_mb:.1f} MB")

            # 대용량 파일 처리
            if self.use_dask or file_size_mb > 1000:
                try:
                    import dask.dataframe as dd
                    print(f"[ModelPredictor] Dask 모드로 대용량 파일 처리 중...")
                    ddf = dd.read_parquet(self.predictions_path) if self.predictions_path.endswith('.parquet') \
                          else dd.read_csv(self.predictions_path)
                    # 필요한 경우 pandas로 변환 (메모리 주의)
                    self.predictions_df = ddf.compute()
                except ImportError:
                    print(f"[ModelPredictor] ⚠️  Dask 미설치, pandas로 로드 시도...")
                    self._load_with_pandas()
            else:
                self._load_with_pandas()

            # 스키마 검증
            self._validate_schema()

            print(f"[ModelPredictor] ✅ 로드 완료: {len(self.predictions_df):,} 예측값")
            print(f"[ModelPredictor] 유저 수: {self.predictions_df['user_id'].nunique():,}명")
            print(f"[ModelPredictor] 아이템 수: {self.predictions_df['item_id'].nunique():,}개")

            self.is_simulation_mode = False

        except Exception as e:
            print(f"[ModelPredictor] ❌ 로드 실패: {e}")
            print(f"[ModelPredictor] 시뮬레이션 모드로 폴백...")
            self.predictions_df = None

    def _load_with_pandas(self):
        """Pandas로 파일 로드"""
        if self.predictions_path.endswith('.parquet'):
            self.predictions_df = pd.read_parquet(self.predictions_path)
        else:
            self.predictions_df = pd.read_csv(self.predictions_path)

    def _validate_schema(self):
        """스키마 검증"""
        required_cols = ['user_id', 'item_id', 'score']
        missing_cols = [col for col in required_cols if col not in self.predictions_df.columns]

        if missing_cols:
            raise ValueError(f"필수 컬럼 누락: {missing_cols}. "
                           f"현재 컬럼: {list(self.predictions_df.columns)}")

        # 점수 범위 확인
        score_min = self.predictions_df['score'].min()
        score_max = self.predictions_df['score'].max()
        print(f"[ModelPredictor] 점수 범위: [{score_min:.4f}, {score_max:.4f}]")

        # 중복 확인
        duplicates = self.predictions_df.duplicated(subset=['user_id', 'item_id']).sum()
        if duplicates > 0:
            print(f"[ModelPredictor] ⚠️  중복 예측 발견: {duplicates}개 (최고 점수만 사용)")
            self.predictions_df = self.predictions_df.sort_values('score', ascending=False)\
                                                     .drop_duplicates(subset=['user_id', 'item_id'], keep='first')

    def get_candidate_scores(self, user_id, target_item_id, n_candidates=100):
        """
        유저의 후보 아이템 점수 반환

        Returns:
            (item_ids, scores, target_idx) tuple
            - item_ids: 후보 아이템 ID 리스트
            - scores: 각 아이템의 예측 점수
            - target_idx: 정답 아이템의 인덱스 (없으면 -1)
        """
        if self.predictions_df is not None and not self.is_simulation_mode:
            # 실제 모델 예측 사용
            user_preds = self.predictions_df[
                self.predictions_df['user_id'] == user_id
            ].sort_values('score', ascending=False).head(n_candidates)

            if len(user_preds) == 0:
                # 해당 유저에 대한 예측이 없음 (Cold-start)
                print(f"[ModelPredictor] ⚠️  유저 {user_id}에 대한 예측 없음, 시뮬레이션으로 폴백")
                return self._fallback_simulation(target_item_id, n_candidates)

            item_ids = user_preds['item_id'].tolist()
            scores = user_preds['score'].values.copy()  # Copy to avoid modification warnings

            # 타겟 아이템이 후보에 있는지 확인
            if target_item_id in item_ids:
                target_idx = item_ids.index(target_item_id)
            else:
                # 타겟이 Top-N 밖에 있는 경우: 추가 조회 시도
                target_score = self._get_target_score(user_id, target_item_id)

                if target_score is not None:
                    # 실제 점수가 있으면 적절한 위치에 삽입
                    insert_idx = np.searchsorted(-scores, -target_score)  # Descending order
                    item_ids.insert(insert_idx, target_item_id)
                    scores = np.insert(scores, insert_idx, target_score)
                else:
                    # 점수가 없으면 낮은 점수로 끝에 추가
                    target_score = scores.min() * 0.9 if len(scores) > 0 else 0.01
                    item_ids.append(target_item_id)
                    scores = np.append(scores, target_score)

                target_idx = item_ids.index(target_item_id)

            return item_ids, scores, target_idx

        else:
            # Fallback: 시뮬레이션 모드
            return self._fallback_simulation(target_item_id, n_candidates)

    def _get_target_score(self, user_id, target_item_id):
        """특정 유저-아이템 쌍의 점수 조회"""
        if self.predictions_df is None:
            return None

        result = self.predictions_df[
            (self.predictions_df['user_id'] == user_id) &
            (self.predictions_df['item_id'] == target_item_id)
        ]

        if len(result) > 0:
            return result.iloc[0]['score']
        return None

    def _fallback_simulation(self, target_item_id, n_candidates=100):
        """
        폴백: 무작위 점수 생성 (실제 모델 없을 때)

        주의: 이 모드는 프로토타이핑 목적이며, 학술 논문에는 부적합합니다.
             실제 SASRec/BERT4Rec 모델의 예측값 사용을 강력히 권장합니다.
        """
        # 더 현실적인 시뮬레이션: 정답을 상위권에 배치
        item_ids = [f"item_{i}" for i in range(n_candidates)]

        # 정답 아이템을 10~30위 사이 랜덤 배치
        target_rank = np.random.randint(10, min(30, n_candidates))
        item_ids[target_rank] = target_item_id

        # 지수 분포로 점수 생성 (상위권일수록 높은 점수)
        scores = np.exp(-np.arange(n_candidates) * 0.05) + np.random.normal(0, 0.02, n_candidates)
        scores = np.clip(scores, 0.01, 1.0)  # 범위 제한

        return item_ids, scores, target_rank


class NeuroSymbolicEvaluator:
    def __init__(self, data_path, model_predictions_path=None):
        """
        Args:
            data_path: 전처리된 유저 데이터 경로
            model_predictions_path: 추천 모델 예측 파일 경로 (선택적)
        """
        self.data = pd.read_parquet(data_path)
        self.profiler = SemanticPersonaProfiler()
        self.graph = PsychologicalGraphBuilder()
        self.engine = ReflectiveReasoningEngine()
        self.model_predictor = ModelPredictorInterface(model_predictions_path)

        # 충돌 감지기 초기화 (충돌 세션 vs 일반 세션 구분용)
        self.conflict_detector = ConflictDetector(data_path)
        self.conflict_sessions = set()

    def detect_conflict_sessions(self, min_history=10):
        """충돌 세션 사전 감지"""
        print("\n[Conflict Detection] 충돌 세션 감지 중...")
        conflicts_df = self.conflict_detector.detect_conflicts(min_past_history=min_history)

        if len(conflicts_df) > 0:
            self.conflict_sessions = set(conflicts_df['reviewerID'].unique())
            print(f"[Conflict Detection] {len(self.conflict_sessions)}명의 충돌 유저 감지")
        else:
            print(f"[Conflict Detection] 충돌 세션 없음")

        return conflicts_df

    def run_experiment(self, n_samples=100, top_k=10, alpha=1.0, verbose=True):
        """
        뉴로-심볼릭 추천 시스템 통합 실험

        Args:
            n_samples: 실험 샘플 수
            top_k: Hit Rate 계산 기준 (Top-K)
            alpha: 성찰 가중치 영향력 하이퍼파라미터
            verbose: 상세 로그 출력 여부

        Returns:
            실험 결과 DataFrame
        """
        print(f"\n{'='*70}")
        print(f"REFLECT-Rec Evaluation Pipeline")
        print(f"{'='*70}")
        print(f"Samples: {n_samples} | Top-K: {top_k} | Alpha: {alpha}")
        print(f"{'='*70}\n")

        results = []
        detailed_logs = []

        # 다양한 유저 샘플링 (동일 유저 반복 방지)
        # 1. 각 유저별로 하나의 리뷰만 선택
        # 2. 리뷰 텍스트가 있는 유저만 선택 (빈 리뷰 필터링)
        user_sample = self.data[self.data['reviewText'].notna() & (self.data['reviewText'].str.len() > 10)].groupby('reviewerID').first().reset_index()

        # 3. 무작위로 n_samples 유저 선택
        if len(user_sample) >= n_samples:
            sampled_data = user_sample.sample(n=n_samples, random_state=42)
        else:
            sampled_data = user_sample
            print(f"[WARNING] 리뷰가 있는 유저가 {len(user_sample)}명뿐입니다. 요청한 {n_samples}개보다 적습니다.")

        for idx, (i, row) in enumerate(tqdm(
            sampled_data.iterrows(),
            total=len(sampled_data),
            desc="Processing Sessions"
        )):
            user_id = row['reviewerID']
            target_asin = row['asin']
            is_conflict = user_id in self.conflict_sessions

            # === Step 1: Persona Extraction (Neuro) ===
            persona = self.profiler.extract_long_term_persona(
                user_id,
                [{'reviewText': row.get('reviewText', ''), 'brand': row['brand']}]
            )

            # 맥락 신호 추출 (선택적)
            contextual_signals = []
            if row.get('reviewText'):
                contextual_signals = self.profiler.extract_contextual_signals(row['reviewText'])

            # === Step 2: Graph Injection ===
            self.graph.inject_persona(user_id, persona)

            # 타겟 아이템의 심리 속성 결정 (간단히 브랜드 기반)
            # TODO: 실제로는 아이템 메타데이터에서 추출
            item_psych_node = self._infer_item_psychology(row)
            target_item = {
                'brand': row.get('brand', 'Unknown'),
                'category': row.get('category', 'Unknown'),
                'asin': target_asin
            }

            self.graph.add_behavior(user_id, target_asin, row['brand'], item_psych_node)

            # === Step 3: Ontology Path Discovery ===
            # 행동 증거 전달 (향후 확장 가능)
            detected_behaviors = self._detect_behaviors(row)
            paths = self.graph.find_reflection_path(
                user_id,
                target_asin,
                detected_behaviors=detected_behaviors,
                top_k=3
            )

            # === Step 4: Reflective Reasoning ===
            reflection = self.engine.formulate_hypothesis(user_id, persona, target_item, paths)
            w_reflective = reflection.get('w_reflective', 0.0)
            hypothesis_type = reflection.get('hypothesis_type', 'Noise')
            reasoning = reflection.get('reasoning_logic', '')

            # === Step 5: Reranking with Reflection ===
            item_ids, base_scores, target_idx = self.model_predictor.get_candidate_scores(
                user_id, target_asin, n_candidates=100
            )

            # 성찰 가중치 적용: Score_final = Score_base * (1 + alpha * w_reflective)
            proposed_scores = base_scores.copy()
            if target_idx >= 0:
                proposed_scores[target_idx] = base_scores[target_idx] * (1 + alpha * w_reflective)

            # 순위 계산
            rank_baseline = np.where(np.argsort(base_scores)[::-1] == target_idx)[0][0] + 1
            rank_proposed = np.where(np.argsort(proposed_scores)[::-1] == target_idx)[0][0] + 1

            # 결과 저장
            result_entry = {
                'user_id': user_id,
                'item_id': target_asin,
                'is_conflict_session': is_conflict,
                'hypothesis_type': hypothesis_type,
                'w_reflective': w_reflective,
                'rank_baseline': rank_baseline,
                'rank_proposed': rank_proposed,
                'rank_improvement': rank_baseline - rank_proposed,
                'hit_baseline': 1 if rank_baseline <= top_k else 0,
                'hit_proposed': 1 if rank_proposed <= top_k else 0,
                'base_score': base_scores[target_idx] if target_idx >= 0 else 0,
                'proposed_score': proposed_scores[target_idx] if target_idx >= 0 else 0
            }
            results.append(result_entry)

            # 상세 로그 저장 (처음 10개 샘플만)
            if verbose and idx < 10:
                log_entry = {
                    'session_id': idx + 1,
                    'user_id': user_id,
                    'is_conflict': is_conflict,
                    'persona': persona,
                    'contextual_signals': contextual_signals,
                    'detected_behaviors': detected_behaviors,
                    'ontology_paths': paths,
                    'hypothesis': hypothesis_type,
                    'w_reflective': w_reflective,
                    'reasoning': reasoning,
                    'rank_before': rank_baseline,
                    'rank_after': rank_proposed,
                    'rank_delta': rank_baseline - rank_proposed
                }
                detailed_logs.append(log_entry)

        # 결과 DataFrame 생성
        results_df = pd.DataFrame(results)

        # 상세 로그 출력
        if verbose and detailed_logs:
            self._print_detailed_logs(detailed_logs)

        return results_df

    def _infer_item_psychology(self, row):
        """아이템의 심리 속성 추론 (개선된 휴리스틱)"""
        brand = row.get('brand', '') or ''  # None 방어
        brand = brand.lower()
        category = row.get('category', [''])[0] if isinstance(row.get('category'), list) else str(row.get('category', '')).lower()
        price = row.get('price', 0)

        # 가격 정규화
        if price is None:
            price = 0
        elif isinstance(price, str):
            try:
                price = float(price.replace('$', '').replace(',', ''))
            except:
                price = 0

        # 1순위: 명품/과시 브랜드 (고가 포함)
        luxury_brands = ['gucci', 'prada', 'louis vuitton', 'chanel', 'dior', 'versace', 'burberry',
                         'michael kors', 'coach', 'kate spade', 'tory burch', 'armani']
        if any(lb in brand for lb in luxury_brands) or price > 150:
            return 'Ostentation'

        # 2순위: 실용/가성비 브랜드 (저가 포함)
        practical_brands = ['hanes', 'fruit of the loom', 'amazon essentials', 'kirkland',
                           'carhartt', 'dickies', 'gildan', 'basic']
        if any(pb in brand for pb in practical_brands) or (price > 0 and price < 30):
            return 'Practicality'

        # 3순위: 카테고리 기반 추론
        if 'sport' in category or 'athletic' in category or 'gym' in category:
            return 'Hedonism'  # 운동복 = 쾌락/건강 추구

        if 'fashion' in category or 'trendy' in category or 'streetwear' in category:
            return 'Novelty'  # 트렌디 = 새로움 추구

        # 4순위: 가격대 기반 (중간 가격)
        if 30 <= price <= 150:
            return 'Social_Conformity'  # 중간가 = 대중적 선택

        # 최종 기본값 (정보 부족 시)
        return 'Practicality'  # 의류는 기본적으로 실용성 우선

    def _detect_behaviors(self, row):
        """행동 지표 감지 (간단한 버전)"""
        behaviors = []

        # 가격 기반 (실제로는 과거 평균과 비교 필요)
        # 여기서는 단순화
        price = row.get('price', 0)
        if price is None:
            price = 0
        elif isinstance(price, str):
            try:
                price = float(price.replace('$', '').replace(',', ''))
            except:
                price = 0

        if price > 100:  # 고가 아이템
            behaviors.append('Price_Jump')

        return behaviors

    def _print_detailed_logs(self, logs):
        """상세 실험 로그 출력 (처음 10개 샘플)"""
        print("\n" + "="*70)
        print("DETAILED SESSION LOGS (First 10 Samples)")
        print("="*70)

        for log in logs:
            print(f"\n{'─'*70}")
            print(f"[Session #{log['session_id']}] User: {log['user_id']}")
            print(f"Conflict Session: {'✓ YES' if log['is_conflict'] else '✗ NO'}")
            print(f"{'─'*70}")

            print(f"\n1️⃣  PERSONA EXTRACTION (Neuro)")
            print(f"   Core Values: {log['persona']}")
            if log['contextual_signals']:
                print(f"   Contextual Signals: {log['contextual_signals']}")

            print(f"\n2️⃣  ONTOLOGY PATH DISCOVERY (Symbolic)")
            if log['ontology_paths']:
                for i, (path, score) in enumerate(log['ontology_paths'][:2], 1):
                    print(f"   Path {i}: {' → '.join(path)}")
                    print(f"            (score: {score:.3f})")
            else:
                print(f"   No path found")

            if log['detected_behaviors']:
                print(f"   Detected Behaviors: {log['detected_behaviors']}")

            print(f"\n3️⃣  REFLECTIVE REASONING (LLM)")
            print(f"   Hypothesis: {log['hypothesis']}")
            print(f"   w_reflective: {log['w_reflective']:.3f}")
            print(f"   Reasoning: {log['reasoning'][:100]}..." if len(log['reasoning']) > 100 else f"   Reasoning: {log['reasoning']}")

            print(f"\n4️⃣  RERANKING RESULT")
            print(f"   Rank (Baseline): #{log['rank_before']}")
            print(f"   Rank (Proposed): #{log['rank_after']}")

            delta = log['rank_delta']
            if delta > 0:
                print(f"   Improvement: ⬆️ +{delta} positions")
            elif delta < 0:
                print(f"   Degradation: ⬇️ {delta} positions")
            else:
                print(f"   No Change: ━ 0 positions")

        print(f"\n{'='*70}\n")

    def analyze_results(self, results_df, top_k=10):
        """결과 분석 및 리포팅"""
        print(f"\n{'='*70}")
        print(f"FINAL EVALUATION REPORT")
        print(f"{'='*70}")

        # 전체 성능
        hr_baseline = results_df['hit_baseline'].mean()
        hr_proposed = results_df['hit_proposed'].mean()
        avg_rank_baseline = results_df['rank_baseline'].mean()
        avg_rank_proposed = results_df['rank_proposed'].mean()

        print(f"\n[Overall Performance]")
        print(f"  Hit Rate@{top_k} (Baseline):  {hr_baseline:.4f}")
        print(f"  Hit Rate@{top_k} (Proposed):  {hr_proposed:.4f}")
        print(f"  Improvement:                  {((hr_proposed/max(hr_baseline, 0.0001))-1)*100:+.2f}%")
        print(f"\n  Avg Rank (Baseline):          {avg_rank_baseline:.2f}")
        print(f"  Avg Rank (Proposed):          {avg_rank_proposed:.2f}")
        print(f"  Rank Improvement:             {avg_rank_baseline - avg_rank_proposed:+.2f}")

        # 충돌 세션 vs 일반 세션 분석
        if 'is_conflict_session' in results_df.columns:
            conflict_df = results_df[results_df['is_conflict_session'] == True]
            normal_df = results_df[results_df['is_conflict_session'] == False]

            print(f"\n{'─'*70}")
            print(f"[Conflict Sessions Analysis] (N={len(conflict_df)})")
            if len(conflict_df) > 0:
                hr_c_base = conflict_df['hit_baseline'].mean()
                hr_c_prop = conflict_df['hit_proposed'].mean()
                print(f"  Hit Rate@{top_k} (Baseline):  {hr_c_base:.4f}")
                print(f"  Hit Rate@{top_k} (Proposed):  {hr_c_prop:.4f}")
                print(f"  Improvement:                  {((hr_c_prop/max(hr_c_base, 0.0001))-1)*100:+.2f}%")
                print(f"  Avg w_reflective:             {conflict_df['w_reflective'].mean():.3f}")

            print(f"\n[Normal Sessions Analysis] (N={len(normal_df)})")
            if len(normal_df) > 0:
                hr_n_base = normal_df['hit_baseline'].mean()
                hr_n_prop = normal_df['hit_proposed'].mean()
                print(f"  Hit Rate@{top_k} (Baseline):  {hr_n_base:.4f}")
                print(f"  Hit Rate@{top_k} (Proposed):  {hr_n_prop:.4f}")
                print(f"  Improvement:                  {((hr_n_prop/max(hr_n_base, 0.0001))-1)*100:+.2f}%")
                print(f"  Avg w_reflective:             {normal_df['w_reflective'].mean():.3f}")

        # 가설 유형별 분석
        print(f"\n{'─'*70}")
        print(f"[Hypothesis Type Analysis]")
        hypothesis_stats = results_df.groupby('hypothesis_type').agg({
            'w_reflective': 'mean',
            'rank_improvement': 'mean',
            'hit_proposed': 'sum',
            'user_id': 'count'
        }).rename(columns={'user_id': 'count'})
        print(hypothesis_stats)

        print(f"\n{'='*70}\n")

        return {
            'overall': {
                'hr_baseline': hr_baseline,
                'hr_proposed': hr_proposed,
                'improvement': ((hr_proposed/max(hr_baseline, 0.0001))-1)*100
            },
            'conflict': {
                'hr_baseline': conflict_df['hit_baseline'].mean() if len(conflict_df) > 0 else 0,
                'hr_proposed': conflict_df['hit_proposed'].mean() if len(conflict_df) > 0 else 0
            } if 'is_conflict_session' in results_df.columns else {},
            'hypothesis_stats': hypothesis_stats
        }


if __name__ == "__main__":
    # 초기화
    import os
    # Docker 컨테이너 또는 로컬 실행 모두 지원
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_path = os.path.join(base_dir, 'data', 'preprocessed', 'clothing_heavy_users.parquet')

    evaluator = NeuroSymbolicEvaluator(
        data_path=data_path,
        model_predictions_path=None  # 실제 모델 예측 파일 경로 (없으면 시뮬레이션)
    )

    # 충돌 세션 감지
    evaluator.detect_conflict_sessions(min_history=10)

    # 실험 실행 (alpha 값 조정 가능)
    results_df = evaluator.run_experiment(
        n_samples=100,  # 테스트용 10개 샘플
        top_k=10,
        alpha=1.0,  # 성찰 가중치 영향력 (0.5~2.0 범위 실험 권장)
        verbose=False
    )

    # 결과 분석
    analysis = evaluator.analyze_results(results_df, top_k=10)

    # 결과 저장
    results_dir = os.path.join(base_dir, 'data', 'results')
    os.makedirs(results_dir, exist_ok=True)
    results_path = os.path.join(results_dir, 'evaluation_results.csv')
    results_df.to_csv(results_path, index=False)
    print(f"Results saved to: {results_path}")
