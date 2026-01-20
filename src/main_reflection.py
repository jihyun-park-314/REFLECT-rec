import pandas as pd
import os
from utils.conflict_detector import ConflictDetector
from agents.reflection_agent import AgentReflector
from tqdm import tqdm
from dotenv import load_dotenv

# 환경 변수 로드 (OPENAI_API_KEY)
load_dotenv()

def run_reflection_pipeline(sample_size=100):
    print("--- [Step 1] Detecting Conflicts in Data ---")
    
    # 1. 충돌 감지기 초기화 및 실행
    # 전처리된 '헤비 유저' 데이터를 읽어옵니다.
    detector = ConflictDetector('./data/preprocessed/clothing_heavy_users.parquet')
    
    # 가격 격차(Price Delta) 등이 발생한 유저 세션을 추출합니다.
    # 초기 테스트를 위해 sample_size만큼만 가져옵니다.
    conflict_df = detector.detect_conflicts(min_past_history=10)
    
    # 분석 가치가 높은 샘플(예: 가격 격차가 큰 순서 등)을 우선적으로 선택
    # 여기서는 간단히 상위 샘플을 추출합니다.
    target_samples = conflict_df.head(sample_size)
    print(f"Detected {len(conflict_df)} conflicts. Proceeding with {sample_size} samples for reflection.")

    # 2. 성찰 에이전트 초기화
    reflector = AgentReflector(model="gpt-4-turbo")
    
    # 3. 성찰 루프 실행
    reflection_results = []
    
    print(f"--- [Step 2] Agent Reflection (Target: {sample_size} sessions) ---")
    for _, row in tqdm(target_samples.iterrows(), total=len(target_samples)):
        try:
            # 에이전트에게 성찰 요청
            report = reflector.reflect_on_price_leap(
                user_id=row['reviewerID'],
                past_history=row['past_history'],
                target_item=row['target_item']
            )
            
            # 결과 저장
            reflection_results.append({
                'reviewerID': row['reviewerID'],
                'target_asin': row['target_item']['asin'],
                'target_brand': row['target_item']['brand'],
                'target_price': row['target_item'].get('price_val', 0),
                'conflict_type': row['conflict_type'],
                'reflection_report': report
            })
        except Exception as e:
            print(f"Error processing user {row['reviewerID']}: {e}")
            continue

    # 4. 결과 저장
    if reflection_results:
        final_df = pd.DataFrame(reflection_results)
        output_path = './data/results/final_reflection_results.parquet'
        os.makedirs('./data/results', exist_ok=True)
        final_df.to_parquet(output_path, index=False)
        print(f"\n[Success] Reflection data generated: {output_path}")
        print(final_df[['reviewerID', 'target_brand', 'conflict_type']].head())
    else:
        print("[Fail] No reflection results generated.")

if __name__ == "__main__":
    # 처음에는 API 비용과 시간을 고려하여 50~100개 정도로 테스트해보는 것을 권장합니다.
    run_reflection_pipeline(sample_size=50)