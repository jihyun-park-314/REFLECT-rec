import os
from openai import OpenAI

class RecExplainer:
    def __init__(self, model="gpt-4-turbo"):
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.model = model

    def generate_explanation(self, analysis_summary, target_item):
        """성찰 내용을 바탕으로 유저에게 보여줄 친화적인 추천 문구 생성"""
        
        prompt = f"""
        당신은 유저의 마음을 읽는 쇼핑 큐레이터입니다. 
        아래의 '성찰 분석' 내용을 바탕으로, 유저가 이 상품({target_item['brand']})을 
        왜 추천받았는지 기분 좋게 이해할 수 있도록 1~2문장의 짧은 추천 메시지를 작성하세요.

        [성찰 분석 내용]
        {analysis_summary}

        [메시지 가이드라인]
        - 유저의 평소 취향과 현재의 특별한 선택을 모두 존중할 것.
        - "평소에는 ~를 선호하시지만, 이번에는 ~를 위해 준비했습니다"와 같은 논리 구조 사용.
        """
        
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7
        )
        return response.choices[0].message.content

if __name__ == "__main__":
    # 샘플 테스트
    explainer = RecExplainer()
    sample_analysis = "유저는 평소 실용적인 스포츠 의류를 선호하나, 현재 고가 시계를 조회하는 것은 졸업 시즌을 맞이한 자신을 위한 보상 소비로 판단됨."
    sample_item = {'brand': 'Michael Kors'}
    
    msg = explainer.generate_explanation(sample_analysis, sample_item)
    print(f"Generated Message: {msg}")