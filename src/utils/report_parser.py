import pandas as pd
import re
import os

def parse_reflection_results(input_path, output_path):
    """성찰 리포트에서 점수와 요약을 추출하여 정량화"""
    if not os.path.exists(input_path):
        print(f"[Error] File not found: {input_path}")
        return None

    df = pd.read_parquet(input_path)
    
    scores = []
    summaries = []
    
    for report in df['reflection_report']:
        # Reflection_Score 추출
        score_match = re.search(r"Reflection_Score:\s*([\d\.]+)", report)
        score = float(score_match.group(1)) if score_match else 0.5
        
        # Analysis 섹션 추출
        analysis_match = re.search(r"Analysis:\s*(.*)", report, re.DOTALL)
        if analysis_match:
            summary = analysis_match.group(1).split("Strategy:")[0].strip()
        else:
            summary = "분석 내용 없음"
            
        scores.append(score)
        summaries.append(summary)
    
    df['reflection_score'] = scores
    df['analysis_summary'] = summaries
    
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    df.to_parquet(output_path, index=False)
    print(f"--- [Step 1] Report Parsing Completed: {output_path} ---")
    return df

if __name__ == "__main__":
    # 동일 파일 내의 함수를 직접 호출하므로 import 문이 필요 없습니다.
    parse_reflection_results(
        './data/results/final_reflection_results.parquet', 
        './data/results/quantified_reflection.parquet'
    )