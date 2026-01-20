"""
Alpha Sensitivity Analysis Script

성찰 가중치 영향력(alpha) 하이퍼파라미터 최적화 실험
"""

import pandas as pd
import matplotlib.pyplot as plt
from final_evaluation import NeuroSymbolicEvaluator

def run_alpha_sensitivity_analysis(
    data_path,
    model_predictions_path=None,
    alpha_range=[1.0, 1.5, 2.0],
    n_samples=50,
    top_k=10
):
    """
    다양한 alpha 값에 대한 성능 비교

    Args:
        alpha_range: 테스트할 alpha 값 리스트
        n_samples: 샘플 수
        top_k: Hit Rate 기준
    """
    print(f"\n{'='*70}")
    print(f"Alpha Sensitivity Analysis")
    print(f"{'='*70}")
    print(f"Testing alpha values: {alpha_range}")
    print(f"Samples: {n_samples} | Top-K: {top_k}")
    print(f"{'='*70}\n")

    evaluator = NeuroSymbolicEvaluator(data_path, model_predictions_path)
    evaluator.detect_conflict_sessions(min_history=10)

    results_summary = []

    for alpha in alpha_range:
        print(f"\n{'─'*70}")
        print(f"Testing Alpha = {alpha}")
        print(f"{'─'*70}")

        # 실험 실행 (verbose=False로 로그 생략)
        results_df = evaluator.run_experiment(
            n_samples=n_samples,
            top_k=top_k,
            alpha=alpha,
            verbose=False
        )

        # 지표 계산
        hr_baseline = results_df['hit_baseline'].mean()
        hr_proposed = results_df['hit_proposed'].mean()
        improvement = ((hr_proposed/max(hr_baseline, 0.0001))-1)*100

        # 충돌 세션 성능
        conflict_df = results_df[results_df['is_conflict_session'] == True]
        if len(conflict_df) > 0:
            hr_conflict_baseline = conflict_df['hit_baseline'].mean()
            hr_conflict_proposed = conflict_df['hit_proposed'].mean()
            conflict_improvement = ((hr_conflict_proposed/max(hr_conflict_baseline, 0.0001))-1)*100
        else:
            conflict_improvement = 0

        results_summary.append({
            'alpha': alpha,
            'hr_baseline': hr_baseline,
            'hr_proposed': hr_proposed,
            'improvement_%': improvement,
            'conflict_improvement_%': conflict_improvement,
            'avg_rank_baseline': results_df['rank_baseline'].mean(),
            'avg_rank_proposed': results_df['rank_proposed'].mean()
        })

        print(f"  HR@{top_k} (Baseline): {hr_baseline:.4f}")
        print(f"  HR@{top_k} (Proposed): {hr_proposed:.4f}")
        print(f"  Improvement: {improvement:+.2f}%")

    # 결과 요약 DataFrame
    summary_df = pd.DataFrame(results_summary)

    # 결과 출력
    print(f"\n{'='*70}")
    print(f"ALPHA SENSITIVITY SUMMARY")
    print(f"{'='*70}\n")
    print(summary_df.to_string(index=False))
    print(f"\n{'='*70}\n")

    # 최적 alpha 찾기
    best_alpha = summary_df.loc[summary_df['improvement_%'].idxmax(), 'alpha']
    print(f"🎯 Optimal Alpha: {best_alpha}")
    print(f"   Best Improvement: {summary_df['improvement_%'].max():+.2f}%\n")

    # 시각화
    plot_alpha_sensitivity(summary_df, top_k)

    return summary_df


def plot_alpha_sensitivity(summary_df, top_k):
    """Alpha에 따른 성능 변화 시각화"""
    import os

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Plot 1: Hit Rate vs Alpha
    axes[0].plot(summary_df['alpha'], summary_df['hr_baseline'],
                 'o--', label='Baseline', color='gray', linewidth=2)
    axes[0].plot(summary_df['alpha'], summary_df['hr_proposed'],
                 'o-', label='Proposed (REFLECT-Rec)', color='blue', linewidth=2)
    axes[0].set_xlabel('Alpha (Reflection Weight Multiplier)', fontsize=12)
    axes[0].set_ylabel(f'Hit Rate@{top_k}', fontsize=12)
    axes[0].set_title('Performance vs Alpha', fontsize=14, fontweight='bold')
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    # Plot 2: Improvement Percentage
    axes[1].plot(summary_df['alpha'], summary_df['improvement_%'],
                 'o-', color='green', linewidth=2, label='Overall')
    axes[1].plot(summary_df['alpha'], summary_df['conflict_improvement_%'],
                 's--', color='red', linewidth=2, label='Conflict Sessions')
    axes[1].axhline(0, color='black', linestyle='--', linewidth=1, alpha=0.5)
    axes[1].set_xlabel('Alpha (Reflection Weight Multiplier)', fontsize=12)
    axes[1].set_ylabel('Improvement (%)', fontsize=12)
    axes[1].set_title('Relative Improvement vs Alpha', fontsize=14, fontweight='bold')
    axes[1].legend()
    axes[1].grid(True, alpha=0.3)

    # 경로 설정
    is_docker = os.path.exists('/.dockerenv')
    if is_docker:
        results_dir = '/app/data/results'
    else:
        results_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'results')

    os.makedirs(results_dir, exist_ok=True)
    plot_path = os.path.join(results_dir, 'alpha_sensitivity.png')

    plt.tight_layout()
    plt.savefig(plot_path, dpi=300, bbox_inches='tight')
    print(f"📊 Plot saved to: {plot_path}")
    plt.close()


if __name__ == "__main__":
    import os

    # 경로 설정 (Docker/로컬 자동 감지)
    is_docker = os.path.exists('/.dockerenv')
    if is_docker:
        base_dir = '/app'
    else:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    data_path = os.path.join(base_dir, 'data', 'preprocessed', 'clothing_heavy_users.parquet')
    results_dir = os.path.join(base_dir, 'data', 'results')
    os.makedirs(results_dir, exist_ok=True)

    # Alpha 민감도 분석 실행
    summary_df = run_alpha_sensitivity_analysis(
        data_path=data_path,
        model_predictions_path=None,  # 실제 모델 파일 경로
        alpha_range=[1.0, 1.5, 2.0, 3.0],
        n_samples=50,
        top_k=10
    )

    # 결과 저장
    results_path = os.path.join(results_dir, 'alpha_sensitivity_results.csv')
    summary_df.to_csv(results_path, index=False)
    print(f"💾 Results saved to: {results_path}\n")
