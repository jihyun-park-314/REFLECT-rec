import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

class AgentReflector:
    def __init__(self, model="gpt-4-turbo"):
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.model = model

    def _generate_reflection_prompt(self, user_persona, past_history, target_item, price_delta):
        """에이전트에게 전달할 성찰용 시스템 프롬프트 및 컨텍스트 구성"""
        
        prompt = f"""
        당신은 세계 최고의 소비자 심리학자이자 추천 시스템 에이전트입니다.
        현재 한 유저의 소비 패턴에서 심각한 '가격 충돌(Price Conflict)'이 감지되었습니다.
        당신의 임무는 이 충돌의 원인을 성찰(Reflection)하여 추천 엔진이 어떤 가중치를 주어야 할지 결정하는 것입니다.

        [유저 정보]
        - 장기 페르소나 요약: {user_persona}
        - 과거 평균 구매가: ${sum([p['price_val'] for p in past_history]) / len(past_history):.2f}
        
        [현재 상황]
        - 현재 클릭 아이템: {target_item['brand']} - {target_item['asin']}
        - 현재 가격: ${target_item['price_val']}
        - 가격 격차 (Price Delta): ${price_delta:.2f} (평소보다 {price_delta / (sum([p['price_val'] for p in past_history]) / len(past_history)):.1f}배 비쌈)

        [성찰 과제]
        1. 이 유저는 왜 평소의 '가성비' 지향적 가치관을 깨고 고가 제품을 보고 있습니까?
        2. 이것이 '일시적 선물 맥락'인지, 아니면 '라이프스타일 상향(Trading-up)'인지 분석하세요.
        3. 추천 엔진은 이제부터 '프리미엄' 상품의 비중을 높여야 합니까, 아니면 일시적 현상으로 보고 기존 패턴을 유지해야 합니까?

        [출력 형식]
        - Reflection_Score: (0.0 ~ 1.0, 1.0일수록 급격한 취향 변화로 인정)
        - Analysis: (심리학적 근거를 담은 3문장 이내 성찰)
        - Strategy: (추천 가중치 조정 전략)
        """
        return prompt

    def reflect_on_price_leap(self, user_id, past_history, target_item):
        """가격 급등 상황에 대한 성찰 수행"""
        
        # 1. 가격 수치 정제 (예: '$120.74' -> 120.74)
        def clean_price(p_str):
            try: return float(str(p_str).replace('$', '').split('-')[0].strip())
            except: return 0.0

        for p in past_history: p['price_val'] = clean_price(p.get('price', 0))
        target_item['price_val'] = clean_price(target_item.get('price', 0))
        
        avg_past_price = sum([p['price_val'] for p in past_history]) / len(past_history)
        price_delta = target_item['price_val'] - avg_past_price

        # 2. 유저 리뷰 기반 페르소나 요약 (실제로는 사전에 생성해둔 값을 사용)
        user_persona = "주로 가성비가 좋은 운동복과 실용적인 티셔츠를 구매하며, 리뷰에서 'Durability'와 'Value'를 강조하는 실용주의자."

        # 3. LLM 성찰 요청
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "You are a professional Consumer Psychologist Agent."},
                {"role": "user", "content": self._generate_reflection_prompt(user_persona, past_history, target_item, price_delta)}
            ],
            temperature=0.7
        )

        reflection_report = response.choices[0].message.content
        return reflection_report

if __name__ == "__main__":
    # 테스트용 가상 데이터
    sample_past = [
        {'brand': 'Hanes', 'price': '$15.00'},
        {'brand': 'Gildan', 'price': '$12.00'},
        {'brand': 'Amazon Essentials', 'price': '$18.00'}
    ]
    sample_target = {'brand': 'Michael Kors', 'asin': 'B0085F7MH6', 'price': '$120.74'}
    
    reflector = AgentReflector()
    report = reflector.reflect_on_price_leap("A001170867ZBE", sample_past, sample_target)
    print("--- [Agent Reflection Report] ---")
    print(report)