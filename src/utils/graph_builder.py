import networkx as nx
import matplotlib.pyplot as plt

class PsychologicalGraphBuilder:
    # [Layer 1] 핵심 가치관 노드 (Core Values)
    CORE_VALUE_NODES = [
        'Practicality',        # 실용성
        'Ostentation',         # 과시성
        'Hedonism',            # 쾌락 추구
        'Novelty',             # 새로움 추구
        'Social_Conformity'    # 사회적 동조
    ]

    # [Layer 2] 맥락적 동기 노드 (Contextual Motivations)
    CONTEXTUAL_NODES = [
        'Special_Occasion',    # 특별한 날 (생일, 기념일)
        'Gift_Giving',         # 선물 구매
        'Status_Signaling',    # 지위 신호 (직장, 사교)
        'Reward_Consumption',  # 자기 보상 소비
        'Trend_Following',     # 트렌드 추종
        'Problem_Solving',     # 문제 해결 목적
        'Exploration',         # 탐색적 소비
        'Replacement'          # 교체 필요 (기존 제품 손상)
    ]

    # [Layer 3] 행동 지표 노드 (Behavioral Indicators)
    BEHAVIORAL_NODES = [
        'Price_Jump',          # 가격 급등 행동
        'Brand_Switch',        # 브랜드 전환
        'Category_Shift',      # 카테고리 이동
        'Purchase_Frequency',  # 구매 빈도 변화
        'Review_Sentiment'     # 리뷰 감성 변화
    ]

    def __init__(self):
        self.G = nx.MultiDiGraph() # 다중 유향 그래프 (다양한 관계 정의 가능)
        self._setup_base_ontology()

    def _setup_base_ontology(self):
        """3계층 심리 온톨로지 구축 (Core → Contextual → Behavioral)"""

        # Layer 1: 핵심 가치관 노드 추가
        self.G.add_nodes_from(self.CORE_VALUE_NODES, layer='core', type='PsychologicalNode')

        # Layer 2: 맥락적 동기 노드 추가
        self.G.add_nodes_from(self.CONTEXTUAL_NODES, layer='contextual', type='ContextualNode')

        # Layer 3: 행동 지표 노드 추가
        self.G.add_nodes_from(self.BEHAVIORAL_NODES, layer='behavioral', type='BehavioralNode')

        # === 상충 관계 (CONFLICTS_WITH) ===
        conflict_edges = [
            ('Practicality', 'Ostentation', 1.0),      # 실용성 ↔ 과시성 (강한 충돌)
            ('Practicality', 'Hedonism', 0.7),         # 실용성 ↔ 쾌락 추구
            ('Ostentation', 'Social_Conformity', 0.5), # 과시 ↔ 동조 (부분 충돌)
            ('Novelty', 'Social_Conformity', 0.6),     # 새로움 ↔ 동조
        ]
        for source, target, weight in conflict_edges:
            self.G.add_edge(source, target, relation='CONFLICTS_WITH', weight=weight, path_score=0.5)
            self.G.add_edge(target, source, relation='CONFLICTS_WITH', weight=weight, path_score=0.5)

        # === 맥락적 전환 (Core → Context) ===
        contextual_edges = [
            # 기존 경로들
            ('Practicality', 'Special_Occasion', 'ENABLES', 0.8),  # 절약가도 특별한 날엔 소비
            ('Special_Occasion', 'Ostentation', 'ENABLES', 0.9),   # 특별한 날 → 과시 소비 허용
            ('Practicality', 'Gift_Giving', 'ENABLES', 0.85),      # 선물 → 실용성 초월
            ('Gift_Giving', 'Ostentation', 'ENABLES', 0.8),
            ('Hedonism', 'Reward_Consumption', 'AMPLIFIES', 0.9),  # 쾌락 추구 → 자기 보상
            ('Ostentation', 'Status_Signaling', 'AMPLIFIES', 0.95),
            ('Novelty', 'Trend_Following', 'AMPLIFIES', 0.9),
            ('Novelty', 'Exploration', 'AMPLIFIES', 0.85),
            ('Practicality', 'Problem_Solving', 'AMPLIFIES', 0.9),
            ('Practicality', 'Replacement', 'AMPLIFIES', 0.85),
            ('Social_Conformity', 'Trend_Following', 'AMPLIFIES', 0.8),

            # 추가 Context_Shift 경로 (더 다양한 맥락 포착)
            ('Hedonism', 'Special_Occasion', 'ENABLES', 0.75),     # 쾌락 추구자도 특별한 날에 과시
            ('Social_Conformity', 'Gift_Giving', 'ENABLES', 0.7), # 동조형도 선물 시 다르게 행동
            ('Novelty', 'Special_Occasion', 'ENABLES', 0.7),       # 새로움 추구자의 특별한 날
            ('Practicality', 'Reward_Consumption', 'ENABLES', 0.8), # 절약가의 자기 보상
            ('Hedonism', 'Status_Signaling', 'ENABLES', 0.75),     # 쾌락주의자의 지위 과시
            ('Social_Conformity', 'Special_Occasion', 'ENABLES', 0.75), # 동조형의 사회적 행사
            ('Ostentation', 'Gift_Giving', 'AMPLIFIES', 0.85),     # 과시형의 선물은 더 과시적
            ('Ostentation', 'Special_Occasion', 'AMPLIFIES', 0.9), # 과시형의 특별한 날
        ]
        for source, target, relation, weight in contextual_edges:
            self.G.add_edge(source, target, relation=relation, weight=weight, path_score=weight)

        # === 행동 증거 연결 (Context → Behavioral) ===
        evidence_edges = [
            ('Special_Occasion', 'Price_Jump', 'EVIDENCED_BY', 1.0),
            ('Gift_Giving', 'Brand_Switch', 'EVIDENCED_BY', 0.9),
            ('Gift_Giving', 'Price_Jump', 'EVIDENCED_BY', 0.85),
            ('Status_Signaling', 'Price_Jump', 'EVIDENCED_BY', 0.95),
            ('Status_Signaling', 'Brand_Switch', 'EVIDENCED_BY', 0.8),
            ('Trend_Following', 'Category_Shift', 'EVIDENCED_BY', 0.9),
            ('Trend_Following', 'Brand_Switch', 'EVIDENCED_BY', 0.85),
            ('Exploration', 'Brand_Switch', 'EVIDENCED_BY', 0.9),
            ('Exploration', 'Category_Shift', 'EVIDENCED_BY', 0.8),
            ('Reward_Consumption', 'Price_Jump', 'EVIDENCED_BY', 0.8),
            ('Problem_Solving', 'Category_Shift', 'EVIDENCED_BY', 0.7),
            ('Replacement', 'Brand_Switch', 'EVIDENCED_BY', 0.6),
        ]
        for source, target, relation, weight in evidence_edges:
            self.G.add_edge(source, target, relation=relation, weight=weight, path_score=weight)

    def inject_persona(self, user_id, persona_vector):
        """LLM이 추출한 페르소나 벡터를 그래프에 주입"""
        self.G.add_node(user_id, type='User')
        
        # persona_vector 예: {"Practicality": 0.8, "Ostentation": 0.2, ...}
        for node, score in persona_vector.items():
            if node in self.G.nodes:
                self.G.add_edge(user_id, node, relation='HAS_VALUE', score=score)

    def add_behavior(self, user_id, item_id, brand, item_psych_node):
        """행동(로그) 데이터 주입"""
        self.G.add_node(item_id, type='Item', brand=brand)
        # 아이템이 특정 심리 속성을 대표함을 연결
        self.G.add_edge(item_id, item_psych_node, relation='REPRESENTS')
        # 유저가 해당 아이템을 클릭/구매했음을 연결
        self.G.add_edge(user_id, item_id, relation='INTERACTED_WITH')

    def find_reflection_path(self, user_id, target_item_id, detected_behaviors=None, top_k=3):
        """
        고도화된 경로 탐색: 행동 증거를 포함한 경로에 우선순위 부여

        Args:
            user_id: 유저 ID
            target_item_id: 타겟 아이템 ID
            detected_behaviors: 감지된 행동 노드 리스트 (예: ['Price_Jump', 'Brand_Switch'])
            top_k: 반환할 상위 경로 개수

        Returns:
            List of (path, score) tuples - 경로와 타당성 점수
        """
        # 유저의 주 가치관 노드 찾기
        user_values = [v for u, v, d in self.G.out_edges(user_id, data=True) if d['relation'] == 'HAS_VALUE']
        # 타겟 아이템의 심리 노드 찾기
        item_values = [v for u, v, d in self.G.out_edges(target_item_id, data=True) if d['relation'] == 'REPRESENTS']

        if detected_behaviors is None:
            detected_behaviors = []

        path_candidates = []

        for uv in user_values:
            for iv in item_values:
                try:
                    # 모든 단순 경로 탐색 (최대 길이 5로 제한)
                    all_paths = list(nx.all_simple_paths(self.G, source=uv, target=iv, cutoff=5))

                    for path in all_paths:
                        # 경로 점수 계산
                        score = self._calculate_path_score(path, detected_behaviors)
                        path_candidates.append((path, score))

                except nx.NetworkXNoPath:
                    continue

        # 점수 기준 내림차순 정렬 후 상위 k개 반환
        path_candidates.sort(key=lambda x: x[1], reverse=True)

        # 반환 형식: 이전 버전과의 호환성을 위해 경로 리스트만 반환 (점수는 메타데이터로 보존)
        top_paths = path_candidates[:top_k]

        if not top_paths:
            return []  # 경로 없음

        # 경로와 점수를 함께 반환
        return top_paths

    def _calculate_path_score(self, path, detected_behaviors):
        """
        경로의 타당성 점수 계산

        점수 기준:
        1. 경로 상의 엣지 가중치 곱 (path_score)
        2. 행동 증거 포함 여부 (보너스 점수)
        3. 경로 길이 페널티 (짧을수록 선호)
        """
        if len(path) < 2:
            return 0.0

        # 1. 엣지 가중치 곱 계산
        edge_score = 1.0
        for i in range(len(path) - 1):
            source, target = path[i], path[i + 1]
            # MultiDiGraph에서 첫 번째 엣지의 path_score 사용
            edge_data = self.G.get_edge_data(source, target, key=0)
            if edge_data and 'path_score' in edge_data:
                edge_score *= edge_data['path_score']
            else:
                edge_score *= 0.5  # 기본값

        # 2. 행동 증거 보너스 (경로에 감지된 행동 노드가 포함되면 +0.3)
        behavior_bonus = 0.0
        for behavior in detected_behaviors:
            if behavior in path:
                behavior_bonus += 0.3

        # 3. 경로 길이 페널티 (길이 2: 1.0, 길이 3: 0.9, 길이 4: 0.8, ...)
        length_penalty = max(0.5, 1.0 - (len(path) - 2) * 0.1)

        # 최종 점수
        final_score = edge_score * length_penalty + behavior_bonus

        return final_score

if __name__ == "__main__":
    builder = PsychologicalGraphBuilder()
    
    # 1. 페르소나 주입
    sample_persona = {"Practicality": 0.9, "Ostentation": 0.1, "Hedonism": 0.3}
    builder.inject_persona("User_A", sample_persona)
    
    # 2. 새로운 돌출 행동 주입 (절약가가 명품 시계를 클릭)
    builder.add_behavior("User_A", "Item_Watch_001", "Michael Kors", "Ostentation")
    
    # 3. 성찰 경로 탐색
    paths = builder.find_reflection_path("User_A", "Item_Watch_001")
    print(f"--- [Knowledge Traversal Result] ---")
    print(f"Reflection Paths: {paths}")