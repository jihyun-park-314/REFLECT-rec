"""
실험 결과 요약 시각화 생성 스크립트

n=100 실험 결과를 바탕으로 주요 인사이트를 시각화합니다.
"""

import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import os
import numpy as np

def create_summary_visualizations(results_csv_path, output_dir):
    """실험 결과 종합 시각화"""

    # 결과 로드
    df = pd.read_csv(results_csv_path)

    print(f"데이터 로드 완료: {len(df)} 세션")
    print(f"충돌 세션: {df['is_conflict_session'].sum()}개")
    print(f"일반 세션: {(~df['is_conflict_session']).sum()}개\n")

    # Figure 생성 (2x2 서브플롯)
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    fig.suptitle('REFLECT-Rec 실험 결과 종합 (n=100)', fontsize=18, fontweight='bold', y=0.995)

    # ============================================
    # Plot 1: 가설 타입별 성능 비교
    # ============================================
    ax1 = axes[0, 0]

    hypothesis_stats = df.groupby('hypothesis_type').agg({
        'hit_proposed': 'mean',
        'rank_improvement': 'mean',
        'w_reflective': 'mean',
        'user_id': 'count'
    }).rename(columns={'user_id': 'count'})

    hypothesis_stats = hypothesis_stats.sort_values('hit_proposed', ascending=False)

    x_pos = np.arange(len(hypothesis_stats))
    bar_width = 0.35

    bars1 = ax1.bar(x_pos - bar_width/2, hypothesis_stats['hit_proposed'] * 100,
                    bar_width, label='Hit@10 (%)', color='#3498db', alpha=0.8)
    bars2 = ax1.bar(x_pos + bar_width/2, hypothesis_stats['rank_improvement'] / 50 * 100,
                    bar_width, label='Rank Improvement (정규화, %)', color='#e74c3c', alpha=0.8)

    ax1.set_xlabel('Hypothesis Type', fontsize=12, fontweight='bold')
    ax1.set_ylabel('Performance (%)', fontsize=12, fontweight='bold')
    ax1.set_title('[1] Hypothesis Type별 성능 비교', fontsize=14, fontweight='bold')
    ax1.set_xticks(x_pos)
    ax1.set_xticklabels(hypothesis_stats.index, fontsize=11)
    ax1.legend(fontsize=10)
    ax1.grid(True, alpha=0.3, axis='y')

    # 카운트 표시
    for i, (idx, row) in enumerate(hypothesis_stats.iterrows()):
        ax1.text(i, -8, f"N={int(row['count'])}", ha='center', fontsize=10, fontweight='bold')

    # ============================================
    # Plot 2: 순위 분포 비교 (Baseline vs Proposed)
    # ============================================
    ax2 = axes[0, 1]

    bins = np.arange(0, 105, 10)
    ax2.hist(df['rank_baseline'], bins=bins, alpha=0.6, label='Baseline', color='gray', edgecolor='black')
    ax2.hist(df['rank_proposed'], bins=bins, alpha=0.6, label='REFLECT-Rec', color='#2ecc71', edgecolor='black')

    ax2.axvline(df['rank_baseline'].mean(), color='gray', linestyle='--', linewidth=2, label=f'Baseline 평균: {df["rank_baseline"].mean():.1f}')
    ax2.axvline(df['rank_proposed'].mean(), color='#27ae60', linestyle='--', linewidth=2, label=f'REFLECT 평균: {df["rank_proposed"].mean():.1f}')

    ax2.set_xlabel('Rank', fontsize=12, fontweight='bold')
    ax2.set_ylabel('Frequency', fontsize=12, fontweight='bold')
    ax2.set_title('[2] 순위 분포 (Baseline vs REFLECT-Rec)', fontsize=14, fontweight='bold')
    ax2.legend(fontsize=10)
    ax2.grid(True, alpha=0.3, axis='y')

    # ============================================
    # Plot 3: w_reflective vs Rank Improvement 상관관계
    # ============================================
    ax3 = axes[1, 0]

    # 가설 타입별 색상
    colors = {'Context_Shift': '#e74c3c', 'Identity_Shift': '#3498db', 'Noise': '#95a5a6'}

    for hypothesis_type in df['hypothesis_type'].unique():
        subset = df[df['hypothesis_type'] == hypothesis_type]
        ax3.scatter(subset['w_reflective'], subset['rank_improvement'],
                   alpha=0.6, s=80, label=hypothesis_type, color=colors.get(hypothesis_type, 'gray'))

    # 추세선
    z = np.polyfit(df['w_reflective'], df['rank_improvement'], 1)
    p = np.poly1d(z)
    x_trend = np.linspace(df['w_reflective'].min(), df['w_reflective'].max(), 100)
    ax3.plot(x_trend, p(x_trend), "k--", alpha=0.5, linewidth=2, label=f'추세선 (기울기={z[0]:.1f})')

    ax3.set_xlabel('w_reflective (LLM 확신도)', fontsize=12, fontweight='bold')
    ax3.set_ylabel('Rank Improvement', fontsize=12, fontweight='bold')
    ax3.set_title('[3] LLM 확신도 vs 순위 개선 상관관계', fontsize=14, fontweight='bold')
    ax3.legend(fontsize=10)
    ax3.grid(True, alpha=0.3)

    # 상관계수 표시
    corr = df[['w_reflective', 'rank_improvement']].corr().iloc[0, 1]
    ax3.text(0.05, 0.95, f'Correlation: {corr:.3f}',
            transform=ax3.transAxes, fontsize=11, verticalalignment='top',
            bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

    # ============================================
    # Plot 4: 충돌 세션 vs 일반 세션 비교
    # ============================================
    ax4 = axes[1, 1]

    conflict_stats = df.groupby('is_conflict_session').agg({
        'hit_baseline': 'mean',
        'hit_proposed': 'mean',
        'rank_improvement': 'mean',
        'w_reflective': 'mean'
    })

    x_labels = ['일반 세션', '충돌 세션']
    x_pos = np.arange(len(x_labels))
    bar_width = 0.25

    baseline_hr = [conflict_stats.loc[False, 'hit_baseline'] * 100,
                   conflict_stats.loc[True, 'hit_baseline'] * 100]
    proposed_hr = [conflict_stats.loc[False, 'hit_proposed'] * 100,
                   conflict_stats.loc[True, 'hit_proposed'] * 100]
    avg_w = [conflict_stats.loc[False, 'w_reflective'],
             conflict_stats.loc[True, 'w_reflective']]

    bars1 = ax4.bar(x_pos - bar_width, baseline_hr, bar_width,
                    label='Baseline Hit@10', color='gray', alpha=0.7)
    bars2 = ax4.bar(x_pos, proposed_hr, bar_width,
                    label='REFLECT Hit@10', color='#2ecc71', alpha=0.7)
    bars3 = ax4.bar(x_pos + bar_width, np.array(avg_w) * 100, bar_width,
                    label='Avg w_reflective (×100)', color='#f39c12', alpha=0.7)

    ax4.set_xlabel('Session Type', fontsize=12, fontweight='bold')
    ax4.set_ylabel('Performance (%)', fontsize=12, fontweight='bold')
    ax4.set_title('[4] 충돌 세션 vs 일반 세션 성능 비교', fontsize=14, fontweight='bold')
    ax4.set_xticks(x_pos)
    ax4.set_xticklabels(x_labels, fontsize=11)
    ax4.legend(fontsize=10)
    ax4.grid(True, alpha=0.3, axis='y')

    # 값 표시
    for bars in [bars1, bars2, bars3]:
        for bar in bars:
            height = bar.get_height()
            ax4.text(bar.get_x() + bar.get_width()/2., height,
                    f'{height:.1f}',
                    ha='center', va='bottom', fontsize=9)

    # ============================================
    # 저장
    # ============================================
    plt.tight_layout()

    output_path = os.path.join(output_dir, 'experiment_summary_n100.png')
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"\n📊 시각화 저장 완료: {output_path}")

    plt.close()

    # ============================================
    # 추가 플롯: Top 성능 케이스 상세 분석
    # ============================================
    create_top_cases_plot(df, output_dir)

    return output_path


def create_top_cases_plot(df, output_dir):
    """Top 성능 케이스 상세 시각화"""

    fig, axes = plt.subplots(1, 2, figsize=(16, 6))
    fig.suptitle('REFLECT-Rec Top 성능 케이스 분석', fontsize=16, fontweight='bold')

    # ============================================
    # Plot 1: Top 10 순위 개선 케이스
    # ============================================
    ax1 = axes[0]

    top_improvements = df.nlargest(10, 'rank_improvement')

    x_pos = np.arange(len(top_improvements))
    bars = ax1.barh(x_pos, top_improvements['rank_improvement'],
                    color=['#e74c3c' if ht == 'Context_Shift' else '#3498db'
                           for ht in top_improvements['hypothesis_type']])

    ax1.set_yticks(x_pos)
    ax1.set_yticklabels([f"Case #{i+1}\n({ht[:7]})"
                         for i, ht in enumerate(top_improvements['hypothesis_type'])],
                        fontsize=9)
    ax1.set_xlabel('Rank Improvement', fontsize=12, fontweight='bold')
    ax1.set_title('Top 10 순위 개선 케이스', fontsize=14, fontweight='bold')
    ax1.grid(True, alpha=0.3, axis='x')
    ax1.invert_yaxis()

    # 값 표시
    for i, (idx, row) in enumerate(top_improvements.iterrows()):
        ax1.text(row['rank_improvement'] + 1, i,
                f"{row['rank_baseline']:.0f}→{row['rank_proposed']:.0f}",
                va='center', fontsize=9, fontweight='bold')

    # 범례
    red_patch = mpatches.Patch(color='#e74c3c', label='Context_Shift')
    blue_patch = mpatches.Patch(color='#3498db', label='Identity_Shift')
    ax1.legend(handles=[red_patch, blue_patch], loc='lower right', fontsize=10)

    # ============================================
    # Plot 2: Hit@10 성공 케이스 (Baseline 실패)
    # ============================================
    ax2 = axes[1]

    success_cases = df[(df['hit_baseline'] == 0) & (df['hit_proposed'] == 1)]

    if len(success_cases) > 0:
        hypothesis_counts = success_cases['hypothesis_type'].value_counts()

        colors_map = {'Context_Shift': '#e74c3c', 'Identity_Shift': '#3498db', 'Noise': '#95a5a6'}
        pie_colors = [colors_map.get(ht, 'gray') for ht in hypothesis_counts.index]

        wedges, texts, autotexts = ax2.pie(hypothesis_counts, labels=hypothesis_counts.index,
                                           autopct='%1.1f%%', startangle=90, colors=pie_colors,
                                           textprops={'fontsize': 11, 'fontweight': 'bold'})

        ax2.set_title(f'베이스라인 실패 → REFLECT 성공 케이스\n(총 {len(success_cases)}개)',
                     fontsize=14, fontweight='bold')

        # 중앙에 케이스 수 표시
        ax2.text(0, 0, f'{len(success_cases)}', ha='center', va='center',
                fontsize=30, fontweight='bold', color='white',
                bbox=dict(boxstyle='circle', facecolor='black', alpha=0.7))
    else:
        ax2.text(0.5, 0.5, 'No success cases', ha='center', va='center',
                transform=ax2.transAxes, fontsize=16)

    # ============================================
    # 저장
    # ============================================
    plt.tight_layout()

    output_path = os.path.join(output_dir, 'top_cases_analysis.png')
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"📊 Top 케이스 분석 저장 완료: {output_path}")

    plt.close()


if __name__ == "__main__":
    # 경로 설정 (Docker/로컬 자동 감지)
    is_docker = os.path.exists('/.dockerenv')
    if is_docker:
        base_dir = '/app'
    else:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    results_csv = os.path.join(base_dir, 'data', 'results', 'evaluation_results.csv')
    output_dir = os.path.join(base_dir, 'data', 'results')

    if not os.path.exists(results_csv):
        print(f"오류: 결과 파일이 없습니다: {results_csv}")
        print("먼저 final_evaluation.py를 실행하세요.")
        exit(1)

    print("="*70)
    print("REFLECT-Rec 실험 결과 시각화 생성")
    print("="*70)

    create_summary_visualizations(results_csv, output_dir)

    print("\n✅ 모든 시각화 생성 완료!")
    print("="*70)
