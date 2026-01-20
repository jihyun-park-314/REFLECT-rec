"""
성공 케이스 상세 분석 스크립트

평가 결과에서 성능이 크게 향상된 케이스들을 분석하여
왜 REFLECT-Rec이 잘 작동했는지 인사이트를 제공합니다.
"""

import pandas as pd
import os

def analyze_success_cases(results_csv_path, top_n=10):
    """
    성공 케이스 상세 분석

    Args:
        results_csv_path: 평가 결과 CSV 파일 경로
        top_n: 분석할 상위 케이스 수
    """
    print(f"\n{'='*70}")
    print(f"성공 케이스 상세 분석")
    print(f"{'='*70}\n")

    # 결과 로드
    results_df = pd.read_csv(results_csv_path)

    print(f"총 세션 수: {len(results_df)}개")
    print(f"충돌 세션: {results_df['is_conflict_session'].sum()}개")
    print(f"일반 세션: {(~results_df['is_conflict_session']).sum()}개\n")

    # 1. 가장 큰 순위 개선 케이스
    print(f"{'='*70}")
    print(f"[1] 가장 큰 순위 개선을 보인 Top {top_n} 케이스")
    print(f"{'='*70}\n")

    top_improvements = results_df.nlargest(top_n, 'rank_improvement')

    for idx, row in top_improvements.iterrows():
        print(f"{'─'*70}")
        print(f"케이스 #{idx+1}: User {row['user_id']}")
        print(f"{'─'*70}")
        print(f"✓ 충돌 세션: {'YES' if row['is_conflict_session'] else 'NO'}")
        print(f"✓ 가설 타입: {row['hypothesis_type']}")
        print(f"✓ 성찰 가중치 (w_reflective): {row['w_reflective']:.3f}")
        print(f"\n✓ 순위 변화:")
        print(f"  - 베이스라인 순위: #{row['rank_baseline']:.0f}")
        print(f"  - 제안 시스템 순위: #{row['rank_proposed']:.0f}")
        print(f"  - 개선도: ⬆️ +{row['rank_improvement']:.0f} 단계")

        # 상세 정보가 있는 경우에만 출력
        if 'reasoning_logic' in results_df.columns and pd.notna(row['reasoning_logic']):
            print(f"\n✓ 추론 근거:")
            print(f"  {row['reasoning_logic']}")

        if 'ontology_evidence' in results_df.columns and pd.notna(row['ontology_evidence']):
            print(f"\n✓ 온톨로지 경로:")
            print(f"  {row['ontology_evidence']}")

        print()

    # 2. Hit@10 성공 케이스 분석
    print(f"\n{'='*70}")
    print(f"[2] Hit@10 성공 케이스 분석")
    print(f"{'='*70}\n")

    success_cases = results_df[results_df['hit_proposed'] == 1]
    failed_baseline = success_cases[success_cases['hit_baseline'] == 0]

    if len(failed_baseline) > 0:
        print(f"베이스라인은 실패했지만 REFLECT-Rec은 성공한 케이스: {len(failed_baseline)}개\n")

        for idx, row in failed_baseline.head(5).iterrows():
            print(f"• User {row['user_id']}: {row['hypothesis_type']}")
            print(f"  순위: {row['rank_baseline']:.0f} → {row['rank_proposed']:.0f} (w={row['w_reflective']:.2f})")
            if 'reasoning_logic' in results_df.columns and pd.notna(row['reasoning_logic']):
                print(f"  근거: {row['reasoning_logic'][:100]}...")
            print()
    else:
        print("베이스라인 실패 → REFLECT-Rec 성공 케이스 없음\n")

    # 3. 가설 타입별 성능 비교
    print(f"{'='*70}")
    print(f"[3] 가설 타입별 성능 분석")
    print(f"{'='*70}\n")

    hypothesis_stats = results_df.groupby('hypothesis_type').agg({
        'w_reflective': 'mean',
        'rank_improvement': 'mean',
        'hit_proposed': 'mean',
        'user_id': 'count'
    }).rename(columns={'user_id': 'count'})

    hypothesis_stats = hypothesis_stats.sort_values('rank_improvement', ascending=False)

    print(hypothesis_stats.to_string())
    print()

    # 4. 충돌 vs 비충돌 세션 비교
    print(f"{'='*70}")
    print(f"[4] 충돌 세션 vs 일반 세션 비교")
    print(f"{'='*70}\n")

    conflict_stats = results_df.groupby('is_conflict_session').agg({
        'hit_baseline': 'mean',
        'hit_proposed': 'mean',
        'rank_baseline': 'mean',
        'rank_proposed': 'mean',
        'rank_improvement': 'mean',
        'w_reflective': 'mean',
        'user_id': 'count'
    }).rename(columns={'user_id': 'count'})

    conflict_stats.index = ['일반 세션', '충돌 세션']
    print(conflict_stats.to_string())
    print()

    # 5. 핵심 인사이트 요약
    print(f"{'='*70}")
    print(f"[5] 핵심 인사이트")
    print(f"{'='*70}\n")

    insights = []

    # 인사이트 1: 충돌 세션 효과성
    if results_df['is_conflict_session'].sum() > 0:
        conflict_improvement = results_df[results_df['is_conflict_session']]['rank_improvement'].mean()
        normal_improvement = results_df[~results_df['is_conflict_session']]['rank_improvement'].mean()
        ratio = conflict_improvement / max(normal_improvement, 0.1)

        insights.append(
            f"1. 충돌 세션에서 REFLECT-Rec의 효과가 {ratio:.1f}배 더 큽니다.\n"
            f"   → 행동 불일치 상황에서 성찰 추론이 특히 유용함"
        )

    # 인사이트 2: 가장 효과적인 가설 타입
    best_hypothesis = hypothesis_stats['rank_improvement'].idxmax()
    best_improvement = hypothesis_stats.loc[best_hypothesis, 'rank_improvement']

    insights.append(
        f"2. '{best_hypothesis}' 가설이 가장 효과적입니다 (평균 +{best_improvement:.1f} 순위 개선).\n"
        f"   → 이 패턴에 대한 온톨로지 경로가 잘 설계됨"
    )

    # 인사이트 3: w_reflective와 성능 상관관계
    high_w_cases = results_df[results_df['w_reflective'] > 0.7]
    if len(high_w_cases) > 0:
        high_w_improvement = high_w_cases['rank_improvement'].mean()
        insights.append(
            f"3. 높은 성찰 가중치(w>0.7) 케이스의 평균 순위 개선: +{high_w_improvement:.1f}\n"
            f"   → LLM이 높은 확신을 가진 경우 실제로 성능도 좋음"
        )

    for insight in insights:
        print(f"✓ {insight}\n")

    print(f"{'='*70}\n")

    return results_df


if __name__ == "__main__":
    # 경로 설정 (Docker/로컬 자동 감지)
    is_docker = os.path.exists('/.dockerenv')
    if is_docker:
        base_dir = '/app'
    else:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # 결과 파일 경로 (n=100 실험 결과 또는 기존 결과)
    results_csv = os.path.join(base_dir, 'data', 'results', 'evaluation_results.csv')

    # n=100 결과가 있으면 그것을 우선 사용
    results_csv_n100 = os.path.join(base_dir, 'data', 'results', 'evaluation_results_n100.csv')
    if os.path.exists(results_csv_n100):
        results_csv = results_csv_n100
        print(f"[n=100 대규모 실험 결과 사용]")
    elif os.path.exists(results_csv):
        print(f"[기존 실험 결과 사용]")
    else:
        print(f"오류: 평가 결과 파일이 없습니다.")
        print(f"먼저 final_evaluation.py를 실행하세요.")
        exit(1)

    # 분석 실행
    analyze_success_cases(results_csv, top_n=10)
