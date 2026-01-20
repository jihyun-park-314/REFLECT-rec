import pandas as pd
import numpy as np
from utils.graph_builder import PsychologicalGraphBuilder
from agents.persona_profiler import SemanticPersonaProfiler

class HybridResearchLoader:
    def __init__(self, alibaba_path, amazon_path):
        self.alibaba_df = pd.read_csv(alibaba_path) # 행동 로그 중심
        self.amazon_df = pd.read_parquet(amazon_path) # 심리/리뷰 중심
        self.graph = PsychologicalGraphBuilder()
        self.profiler = SemanticPersonaProfiler()

    def build_integrated_knowledge_base(self, sample_users=100):
        """아마존의 심리 정보와 알리바바의 행동 패턴을 융합"""
        print("--- [Hybrid] Building Integrated Knowledge Base ---")
        
        # 1. 아마존 데이터를 통한 심리 노드 추출 및 그래프 주입
        for _, row in self.amazon_df.head(sample_users).iterrows():
            # 유저의 과거 리뷰를 바탕으로 장기 페르소나 추출
            # (실제 연구 시에는 과거 n개의 리뷰 리스트를 전달)
            persona = self.profiler.extract_long_term_persona(
                row['reviewerID'], 
                [{'reviewText': row['reviewText'], 'brand': row['brand']}]
            )
            # 지식 그래프에 페르소나(심리 노드 가중치) 주입
            self.graph.inject_persona(row['reviewerID'], persona)

        # 2. 알리바바 카테고리와 아마존 심리 노드 매핑 (Bridge Mapping)
        # 예: 알리바바의 'Electronics' 카테고리는 아마존의 'Practicality' 노드와 연결
        category_mapping = {
            'Electronics': 'Practicality',
            'Fashion': 'Ostentation',
            'Sports': 'Hedonism'
        }
        
        for category, psych_node in category_mapping.items():
            self.graph.G.add_edge(category, psych_node, relation='REPRESENTS')

        print(f"--- [Success] Integrated KB built for {sample_users} users ---")
        return self.graph

    def prepare_reflective_dataset(self):
        """성찰 에이전트가 테스트할 '충돌 세션' 데이터셋 생성"""
        # 알리바바의 PV, Cart, Buy 로그를 활용하여 
        # 유저가 평소와 다른 카테고리를 탐색하는 시점을 포착함
        # (구현 로직: 이전 N개 카테고리 분포와 현재 카테고리 사이의 Entropy 계산)
        pass

if __name__ == "__main__":
    # 데이터 경로 설정
    loader = HybridResearchLoader(
        alibaba_path='./data/raw/UserBehavior.csv',
        amazon_path='./data/preprocessed/clothing_heavy_users.parquet'
    )
    kb_graph = loader.build_integrated_knowledge_base()