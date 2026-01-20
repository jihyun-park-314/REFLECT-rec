import os
import json
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

class SemanticPersonaProfiler:
    # 심리 노드 표준 스키마 정의 (온톨로지와 일치해야 함)
    REQUIRED_PSYCHOLOGICAL_NODES = {
        'Practicality': 0.5,      # 실용성
        'Ostentation': 0.5,       # 과시성
        'Hedonism': 0.5,          # 쾌락 추구
        'Novelty': 0.5,           # 새로움 추구
        'Social_Conformity': 0.5  # 사회적 동조
    }

    def __init__(self, model="gpt-4-turbo"):
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.model = model

    def extract_long_term_persona(self, user_id, reviews_list):
        """유저의 리뷰 리스트를 분석하여 심리 노드 벡터 생성 (방어적 검증 포함)"""

        # 리뷰 텍스트 결합 (최대 토큰 제한 고려)
        combined_reviews = "\n---\n".join([
            f"Item: {r.get('brand', 'Unknown')}\nReview: {r.get('reviewText', '')}"
            for r in reviews_list[:10] # 최근 10개 리뷰 위주
        ])

        # JSON Mode 필수 요구사항: 프롬프트에 "json" 키워드 명시적 포함
        user_content = f"""
        분석할 유저 ID: {user_id}
        [리뷰 시퀀스]
        {combined_reviews}

        위 리뷰들을 분석하여 이 유저의 심리 노드 점수를 **JSON 형식**으로 출력하세요.

        [필수 출력 형식 - 반드시 JSON으로 응답]
        {{
            "Practicality": 0.0~1.0 (실용성 - 가성비, 내구성 중시 정도),
            "Ostentation": 0.0~1.0 (과시성 - 브랜드, 명품 선호 정도),
            "Hedonism": 0.0~1.0 (쾌락 추구 - 감각적 즐거움 우선 정도),
            "Novelty": 0.0~1.0 (새로움 추구 - 트렌디함, 독창성 선호),
            "Social_Conformity": 0.0~1.0 (사회적 동조 - 대중적 선택 따르는 정도),
            "analysis_summary": "간략한 분석 요약 (선택)"
        }}

        주의: 모든 점수는 0.0~1.0 범위의 숫자여야 합니다.
        """

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "당신은 전문 소비자 심리학자입니다. 반드시 JSON 형식으로 응답하세요."},
                    {"role": "user", "content": user_content}
                ],
                response_format={ "type": "json_object" } # JSON 출력 강제
            )

            raw_result = json.loads(response.choices[0].message.content)

            # 스키마 검증 및 방어적 기본값 적용
            return self._validate_and_normalize(raw_result, user_id)

        except Exception as e:
            print(f"[WARNING] LLM 호출 실패 (User: {user_id}): {e}")
            print(f"[FALLBACK] 기본 중립 페르소나 벡터 반환")
            return self.REQUIRED_PSYCHOLOGICAL_NODES.copy()

    def _validate_and_normalize(self, raw_result, user_id):
        """LLM 응답 스키마 검증 및 정규화"""
        validated = {}

        for node, default_value in self.REQUIRED_PSYCHOLOGICAL_NODES.items():
            if node in raw_result:
                try:
                    # 값 범위 검증 (0.0~1.0)
                    score = float(raw_result[node])
                    validated[node] = max(0.0, min(1.0, score))
                except (ValueError, TypeError):
                    print(f"[WARNING] User {user_id}: '{node}' 값이 숫자가 아님 → 기본값 {default_value} 적용")
                    validated[node] = default_value
            else:
                print(f"[WARNING] User {user_id}: '{node}' 누락 → 기본값 {default_value} 적용")
                validated[node] = default_value

        # 추가 필드 보존 (analysis_summary 등)
        for key, value in raw_result.items():
            if key not in validated:
                validated[key] = value

        return validated

    def extract_contextual_signals(self, review_text):
        """
        리뷰 텍스트에서 맥락적 신호 추출 (선택적 기능)

        Args:
            review_text: 단일 리뷰 텍스트

        Returns:
            감지된 맥락 노드 리스트 (예: ['Gift_Giving', 'Special_Occasion'])
        """
        # 키워드 기반 간단한 맥락 감지 (추후 LLM 기반으로 고도화 가능)
        context_signals = []

        text_lower = review_text.lower()

        # Gift_Giving 신호
        gift_keywords = ['gift', 'present', 'birthday', 'anniversary', 'christmas', 'for my', 'for her', 'for him']
        if any(kw in text_lower for kw in gift_keywords):
            context_signals.append('Gift_Giving')

        # Special_Occasion 신호
        occasion_keywords = ['special', 'celebration', 'wedding', 'graduation', 'party', 'event']
        if any(kw in text_lower for kw in occasion_keywords):
            context_signals.append('Special_Occasion')

        # Reward_Consumption 신호
        reward_keywords = ['treat', 'reward', 'deserve', 'finally', 'been wanting', 'splurge']
        if any(kw in text_lower for kw in reward_keywords):
            context_signals.append('Reward_Consumption')

        # Problem_Solving 신호
        problem_keywords = ['replace', 'broke', 'needed', 'fix', 'solution', 'issue']
        if any(kw in text_lower for kw in problem_keywords):
            context_signals.append('Problem_Solving')

        # Exploration 신호
        explore_keywords = ['try', 'first time', 'new', 'curious', 'experiment', 'different']
        if any(kw in text_lower for kw in explore_keywords):
            context_signals.append('Exploration')

        return list(set(context_signals))  # 중복 제거

    def extract_zeroshot_persona(self, recent_items, item_psychology_mapping=None):
        """
        Zero-shot Persona 프로파일링 (Cold-start 대응)

        과거 리뷰가 없는 유저를 위해, 현재 세션에서 상호작용한 아이템들의
        속성(브랜드, 카테고리, 가격)을 기반으로 임시 페르소나 벡터를 생성합니다.

        Args:
            recent_items: 최근 클릭/구매한 아이템 리스트
                         [{brand, category, price, psych_node}, ...]
            item_psychology_mapping: 아이템 → 심리 노드 매핑 (선택)

        Returns:
            dict: 임시 페르소나 벡터 {Practicality: 0.X, Ostentation: 0.X, ...}

        Example:
            >>> recent_items = [
            ...     {'brand': 'Hanes', 'price': 15, 'psych_node': 'Practicality'},
            ...     {'brand': 'Nike', 'price': 80, 'psych_node': 'Hedonism'},
            ...     {'brand': 'Hanes', 'price': 12, 'psych_node': 'Practicality'}
            ... ]
            >>> persona = profiler.extract_zeroshot_persona(recent_items)
            >>> # {'Practicality': 0.67, 'Hedonism': 0.33, ...}
        """
        # 기본값으로 초기화
        persona_scores = {node: 0.0 for node in self.REQUIRED_PSYCHOLOGICAL_NODES.keys()}

        if not recent_items or len(recent_items) == 0:
            print(f"[ZeroShot] 최근 아이템 없음, 중립 페르소나 반환")
            return self.REQUIRED_PSYCHOLOGICAL_NODES.copy()

        # 아이템별 심리 노드 카운트
        node_counts = {node: 0 for node in self.REQUIRED_PSYCHOLOGICAL_NODES.keys()}

        for item in recent_items:
            psych_node = item.get('psych_node')
            if psych_node and psych_node in node_counts:
                node_counts[psych_node] += 1

        # 정규화 (합이 1이 되도록)
        total = sum(node_counts.values())
        if total > 0:
            for node in persona_scores.keys():
                persona_scores[node] = node_counts[node] / total
        else:
            # psych_node 정보가 없으면 브랜드/가격 기반으로 추론
            persona_scores = self._infer_from_attributes(recent_items)

        # Smoothing: 너무 극단적인 값 방지 (최소 0.1, 최대 0.9)
        for node in persona_scores.keys():
            persona_scores[node] = max(0.1, min(0.9, persona_scores[node]))

        # 정규화 (다시 합이 1에 가깝게)
        total = sum(persona_scores.values())
        if total > 0:
            for node in persona_scores.keys():
                persona_scores[node] /= total

        print(f"[ZeroShot] {len(recent_items)}개 아이템 기반 임시 페르소나 생성")
        print(f"[ZeroShot] Top values: {sorted(persona_scores.items(), key=lambda x: x[1], reverse=True)[:3]}")

        return persona_scores

    def _infer_from_attributes(self, items):
        """브랜드/가격 기반 페르소나 추론 (백업 로직)"""
        persona_scores = {node: 0.0 for node in self.REQUIRED_PSYCHOLOGICAL_NODES.keys()}

        # 브랜드 기반 추론 규칙
        luxury_brands = ['gucci', 'prada', 'louis vuitton', 'chanel', 'dior',
                        'versace', 'burberry', 'michael kors', 'coach', 'rolex']
        practical_brands = ['hanes', 'fruit of the loom', 'amazon essentials',
                           'kirkland', 'carhartt', 'dickies', 'gildan']

        brand_signals = {'Ostentation': 0, 'Practicality': 0, 'Hedonism': 0, 'Novelty': 0}

        for item in items:
            brand = str(item.get('brand', '')).lower()
            price = item.get('price', 0)

            # 가격 정규화
            if isinstance(price, str):
                try:
                    price = float(price.replace('$', '').replace(',', ''))
                except:
                    price = 0

            # 브랜드 신호
            if any(lb in brand for lb in luxury_brands):
                brand_signals['Ostentation'] += 1
            elif any(pb in brand for pb in practical_brands):
                brand_signals['Practicality'] += 1

            # 가격 신호
            if price > 150:
                brand_signals['Ostentation'] += 0.5
            elif price > 0 and price < 30:
                brand_signals['Practicality'] += 0.5
            elif 30 <= price <= 150:
                brand_signals['Novelty'] += 0.3  # 중간가 = 트렌드 추종

        # 정규화
        total = sum(brand_signals.values())
        if total > 0:
            for node, count in brand_signals.items():
                persona_scores[node] = count / total

        # 나머지 노드는 균등 분배
        remaining = 1.0 - sum(persona_scores.values())
        unused_nodes = [n for n in persona_scores.keys() if persona_scores[n] == 0]
        if unused_nodes:
            for node in unused_nodes:
                persona_scores[node] = remaining / len(unused_nodes)

        return persona_scores

if __name__ == "__main__":
    # 테스트용 데이터 (앞서 전처리한 데이터 형식)
    sample_reviews = [
        {'brand': 'Hanes', 'reviewText': 'Great value for the price. Very durable after many washes.'},
        {'brand': 'Amazon Essentials', 'reviewText': 'Simple and functional. I don\'t need fancy labels.'}
    ]
    
    profiler = SemanticPersonaProfiler()
    persona_vector = profiler.extract_long_term_persona("USER_001", sample_reviews)
    print(json.dumps(persona_vector, indent=2))