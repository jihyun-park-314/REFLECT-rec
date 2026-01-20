import os
import json
from openai import OpenAI

class ReflectiveReasoningEngine:
    # 가설 타입 표준 스키마
    VALID_HYPOTHESIS_TYPES = {'Context_Shift', 'Identity_Shift', 'Noise'}

    def __init__(self, model="gpt-4-turbo"):
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.model = model

    def formulate_hypothesis(self, user_id, persona_vector, target_item, graph_paths):
        """온톨로지 경로를 바탕으로 심리학적 가설 수립 및 가중치 산출 (방어적 검증 포함)"""

        # 경로가 여러 개인 경우 상위 경로 선택 (점수 기반)
        if graph_paths and len(graph_paths) > 0:
            # graph_paths는 [(path, score), ...] 형태
            if isinstance(graph_paths[0], tuple):
                best_path, best_score = graph_paths[0]
                path_str = " → ".join(best_path)
                path_confidence = f"(경로 타당성 점수: {best_score:.2f})"
            else:
                # 이전 버전 호환성 (경로만 있는 경우)
                path_str = " → ".join(graph_paths[0])
                path_confidence = ""
        else:
            path_str = "No direct path found"
            path_confidence = ""

        # JSON Mode 필수 요구사항: 프롬프트에 "json" 키워드 명시적 포함
        prompt = f"""
        당신은 뉴로-심볼릭 추천 시스템의 '성찰 엔진'입니다.
        사용자의 장기 페르소나와 현재 행동 사이의 충돌을 **3계층 심리 온톨로지 경로**를 이용해 해결하십시오.

        [온톨로지 구조 이해]
        본 시스템의 지식 그래프는 3계층으로 구성됩니다:
        1. **Core Values (핵심 가치관)**: Practicality(실용성), Ostentation(과시성), Hedonism(쾌락), Novelty(새로움), Social_Conformity(동조)
        2. **Contextual Motivations (맥락적 동기)**: Special_Occasion(특별한 날), Gift_Giving(선물), Status_Signaling(지위 신호),
           Reward_Consumption(자기 보상), Trend_Following(트렌드 추종), Exploration(탐색), Problem_Solving(문제 해결), Replacement(교체)
        3. **Behavioral Indicators (행동 증거)**: Price_Jump(가격 급등), Brand_Switch(브랜드 전환), Category_Shift(카테고리 이동)

        경로 예시 해석:
        - "Practicality → Special_Occasion → Price_Jump → Ostentation"
          ⇒ 평소 절약형 유저가 특별한 날(생일, 승진)에 가격 급등 행동을 보이며 과시 소비를 했다는 뜻
        - "Novelty → Exploration → Brand_Switch"
          ⇒ 새로움을 추구하는 유저가 탐색적 소비로 새 브랜드를 시도했다는 뜻

        [입력 데이터]
        - 유저 장기 페르소나: {json.dumps(persona_vector, ensure_ascii=False)}
        - 현재 타겟 아이템: {target_item.get('brand', 'Unknown')} ({target_item.get('category', 'Unknown')})
        - 발견된 온톨로지 경로: {path_str} {path_confidence}

        [추론 미션]
        1. 발견된 경로를 3계층 구조에 맞춰 해석하십시오:
           - Core Value → Contextual Motivation 전환이 있다면 맥락적 이유를 찾으십시오
           - Behavioral Indicator가 경로에 포함되어 있다면 이는 실제 관측된 증거입니다 (신뢰도 높음)

        2. 가설 유형 판단:
           - **Context_Shift**: 맥락적 동기 노드(Special_Occasion, Gift_Giving 등)가 경로에 포함되고, 일시적 상황 설명이 타당한 경우
           - **Identity_Shift**: 경로가 유저의 핵심 가치관 변화를 시사하며(예: Practicality → Ostentation 직접 전환), 지속적 변화 가능성이 높은 경우
           - **Noise**: 경로가 없거나 논리적 설명이 어려운 경우

        3. 성찰 가중치(w_reflective, 0.0~1.0) 산출 기준:
           - 경로 타당성 점수가 높을수록 높은 가중치 부여
           - Behavioral Indicator 포함 경로는 가중치 +0.2 보너스
           - 경로가 짧고 명확할수록 높은 가중치

        [필수 출력 형식 - 반드시 JSON으로 응답]
        {{
            "hypothesis_type": "Context_Shift" 또는 "Identity_Shift" 또는 "Noise" 중 정확히 하나,
            "w_reflective": 0.0~1.0 사이의 숫자 (경로 타당성에 비례),
            "reasoning_logic": "성찰 추론 근거를 1-2문장으로 설명 (어떤 맥락적 동기가 작용했는지 명시)",
            "ontology_evidence": "{path_str}"
        }}

        주의: hypothesis_type은 정확히 "Context_Shift", "Identity_Shift", "Noise" 중 하나여야 하며,
        w_reflective는 0.0~1.0 사이의 숫자여야 합니다. 반드시 JSON 형식으로 응답하세요.
        """

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "심리학 기반 뉴로-심볼릭 추론 엔진입니다. 반드시 JSON 형식으로 응답하세요."},
                    {"role": "user", "content": prompt}
                ],
                response_format={ "type": "json_object" }
            )

            raw_result = json.loads(response.choices[0].message.content)

            # 스키마 검증 및 방어적 기본값 적용
            return self._validate_and_normalize(raw_result, user_id, path_str)

        except Exception as e:
            print(f"[WARNING] LLM 성찰 추론 실패 (User: {user_id}): {e}")
            print(f"[FALLBACK] 기본 Noise 가설 반환 (w_reflective=0.0)")
            return {
                'hypothesis_type': 'Noise',
                'w_reflective': 0.0,
                'reasoning_logic': 'LLM 호출 실패로 인한 기본값',
                'ontology_evidence': path_str
            }

    def _validate_and_normalize(self, raw_result, user_id, path_str):
        """LLM 성찰 추론 응답 검증 및 정규화"""
        validated = {}

        # 1. hypothesis_type 검증
        hypothesis = raw_result.get('hypothesis_type', 'Noise')
        if hypothesis not in self.VALID_HYPOTHESIS_TYPES:
            print(f"[WARNING] User {user_id}: 잘못된 hypothesis_type '{hypothesis}' → 'Noise'로 대체")
            validated['hypothesis_type'] = 'Noise'
        else:
            validated['hypothesis_type'] = hypothesis

        # 2. w_reflective 검증 (0.0~1.0 범위)
        try:
            w_ref = float(raw_result.get('w_reflective', 0.5))
            validated['w_reflective'] = max(0.0, min(1.0, w_ref))
        except (ValueError, TypeError):
            print(f"[WARNING] User {user_id}: w_reflective 값이 숫자가 아님 → 기본값 0.5 적용")
            validated['w_reflective'] = 0.5

        # 3. 추가 필드 보존
        validated['reasoning_logic'] = raw_result.get('reasoning_logic', '추론 근거 없음')
        validated['ontology_evidence'] = raw_result.get('ontology_evidence', path_str)

        return validated

if __name__ == "__main__":
    engine = ReflectiveReasoningEngine()
    
    # 1. 이전 단계에서 얻은 지식 그래프 결과
    persona = {"Practicality": 0.9, "Ostentation": 0.1}
    item = {"brand": "Michael Kors", "category": "Luxury Watch"}
    paths = [['Practicality', 'Special_Occasion', 'Reward_Consumption', 'Ostentation']]
    
    # 2. 가설 수립 실행
    result = engine.formulate_hypothesis("User_A", persona, item, paths)
    print(json.dumps(result, indent=2, ensure_ascii=False))