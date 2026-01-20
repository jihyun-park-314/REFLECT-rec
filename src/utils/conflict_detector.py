import pandas as pd
import numpy as np
from tqdm import tqdm

class ConflictDetector:
    def __init__(self, file_path):
        self.df = pd.read_parquet(file_path)
        
    def detect_conflicts(self, min_past_history=9):
        conflicts = []
        
        # 유저별로 그룹화하여 분석
        grouped = self.df.groupby('reviewerID')
        
        for rid, group in tqdm(grouped, desc="Detecting Conflicts"):
            if len(group) <= min_past_history:
                continue
            
            # 시간순 정렬 (이미 되어있지만 확실히 함)
            group = group.sort_values('unixReviewTime')
            
            # 과거 데이터(Long-term)와 마지막 구매(Short-term / Target) 분리
            past_history = group.iloc[:-1]
            target_action = group.iloc[-1]
            
            # 1. 가격 충돌 감지 (예: 과거 평균 대비 2배 이상의 가격)
            # (데이터 정제 로직 필요: '$120.74' -> 120.74)
            # 여기서는 간단히 브랜드 변화 위주로 로직 예시를 작성합니다.
            
            past_brands = set(past_history['brand'].unique())
            target_brand = target_action['brand']
            
            # 과거에 한 번도 구매하지 않았던 새로운 브랜드이면서 
            # 과거 브랜드들과 성격이 다른 경우 (온톨로지 참조 지점)
            if target_brand not in past_brands:
                conflicts.append({
                    'reviewerID': rid,
                    'past_history': past_history.to_dict('records'),
                    'target_item': target_action.to_dict(),
                    'conflict_type': 'New_Brand_Encounter'
                })
                
        return pd.DataFrame(conflicts)

if __name__ == "__main__":
    detector = ConflictDetector('./data/preprocessed/clothing_heavy_users.parquet')
    conflict_df = detector.detect_conflicts()
    
    # 결과 저장
    conflict_df.to_parquet('./data/preprocessed/detected_conflicts.parquet')
    print(f"Detected {len(conflict_df)} potential conflict sessions.")