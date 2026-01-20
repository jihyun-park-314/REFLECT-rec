# """
# 데이터 전처리 스크립트 (메모리 효율적 버전)
# 원본 Amazon Reviews 데이터에서 reviewText를 포함하여 heavy users 데이터 생성

# 특징:
# - 청크 기반 스트리밍 처리로 메모리 사용 최소화
# - 병목 없이 대용량 데이터 처리
# - 진행 상황 실시간 모니터링
# """

# import gzip
# import json
# import pandas as pd
# from tqdm import tqdm
# import os
# from collections import defaultdict

# def count_lines(file_path):
#     """파일의 총 라인 수 카운트 (진행률 표시용)"""
#     print(f"   파일 크기 확인 중...")
#     with gzip.open(file_path, 'rt', encoding='utf-8') as f:
#         return sum(1 for _ in f)

# def load_metadata_dict(meta_path, chunk_size=10000):
#     """
#     메타데이터를 딕셔너리로 로드 (메모리 효율적)

#     Args:
#         meta_path: 메타데이터 경로
#         chunk_size: 청크 크기

#     Returns:
#         {asin: {brand, price, category}} 딕셔너리
#     """
#     if not meta_path or not os.path.exists(meta_path):
#         return {}

#     print(f"\n[1/5] 메타데이터 로딩 중: {meta_path}")

#     total_lines = count_lines(meta_path)
#     meta_dict = {}

#     with gzip.open(meta_path, 'rt', encoding='utf-8') as f:
#         for line in tqdm(f, total=total_lines, desc="Loading metadata"):
#             try:
#                 meta = json.loads(line.strip())
#                 asin = meta.get('asin')
#                 if asin:
#                     meta_dict[asin] = {
#                         'brand': meta.get('brand'),
#                         'price': meta.get('price'),
#                         'category': meta.get('category')
#                     }
#             except:
#                 continue

#     print(f"   → 메타데이터: {len(meta_dict):,} 아이템")
#     return meta_dict

# def stream_process_reviews(reviews_path, meta_dict, chunk_size=50000):
#     """
#     리뷰를 청크 단위로 스트리밍 처리 (메모리 효율적)

#     Args:
#         reviews_path: 리뷰 데이터 경로
#         meta_dict: 메타데이터 딕셔너리
#         chunk_size: 청크 크기

#     Yields:
#         DataFrame chunks
#     """
#     print(f"\n[2/5] 리뷰 데이터 스트리밍 처리 중: {reviews_path}")
#     print(f"   청크 크기: {chunk_size:,} 리뷰/청크")

#     total_lines = count_lines(reviews_path)

#     chunk = []
#     with gzip.open(reviews_path, 'rt', encoding='utf-8') as f:
#         for line in tqdm(f, total=total_lines, desc="Processing reviews"):
#             try:
#                 review = json.loads(line.strip())

#                 # 필수 필드만 선택
#                 filtered_review = {
#                     'reviewerID': review.get('reviewerID'),
#                     'asin': review.get('asin'),
#                     'overall': review.get('overall'),
#                     'unixReviewTime': review.get('unixReviewTime'),
#                     'reviewText': review.get('reviewText', '')
#                 }

#                 # 메타데이터 병합
#                 asin = filtered_review['asin']
#                 if asin in meta_dict:
#                     filtered_review.update(meta_dict[asin])

#                 chunk.append(filtered_review)

#                 # 청크가 가득 차면 yield
#                 if len(chunk) >= chunk_size:
#                     yield pd.DataFrame(chunk)
#                     chunk = []
#             except:
#                 continue

#         # 남은 데이터 처리
#         if chunk:
#             yield pd.DataFrame(chunk)


# def filter_heavy_users(df, min_reviews=10):
#     """
#     헤비 유저 필터링 (최소 리뷰 수 이상)

#     Args:
#         df: 전체 리뷰 DataFrame
#         min_reviews: 최소 리뷰 수

#     Returns:
#         Filtered DataFrame with heavy users only
#     """
#     print(f"\n[3/4] 헤비 유저 필터링 중 (최소 {min_reviews}개 리뷰)...")

#     # 유저별 리뷰 수 계산
#     user_counts = df['reviewerID'].value_counts()
#     heavy_users = user_counts[user_counts >= min_reviews].index

#     print(f"   → 헤비 유저 수: {len(heavy_users):,} / {len(user_counts):,}")

#     # 헤비 유저만 필터링
#     filtered_df = df[df['reviewerID'].isin(heavy_users)].copy()
#     print(f"   → 필터링 후 리뷰 수: {len(filtered_df):,}")

#     return filtered_df


# def preprocess_reviews(df):
#     """
#     리뷰 데이터 전처리

#     Args:
#         df: 원본 DataFrame

#     Returns:
#         Preprocessed DataFrame
#     """
#     print(f"\n[4/4] 데이터 전처리 중...")

#     # 필수 컬럼 선택
#     required_cols = ['reviewerID', 'asin', 'overall', 'unixReviewTime']

#     # reviewText 컬럼 확인 및 추가
#     if 'reviewText' in df.columns:
#         required_cols.append('reviewText')
#         print(f"   ✓ reviewText 컬럼 포함")
#     else:
#         print(f"   ✗ reviewText 컬럼 없음")

#     # 메타데이터 컬럼 확인
#     optional_cols = ['brand', 'price', 'category']
#     for col in optional_cols:
#         if col in df.columns:
#             required_cols.append(col)
#             print(f"   ✓ {col} 컬럼 포함")

#     # 선택한 컬럼만 유지
#     processed_df = df[required_cols].copy()

#     # 결측치 처리
#     if 'reviewText' in processed_df.columns:
#         # reviewText가 없는 행 제거
#         before_len = len(processed_df)
#         processed_df = processed_df[processed_df['reviewText'].notna()].copy()
#         processed_df = processed_df[processed_df['reviewText'].str.len() > 0].copy()
#         print(f"   → 빈 리뷰 제거: {before_len:,} → {len(processed_df):,}")

#     # 시간순 정렬
#     processed_df = processed_df.sort_values(['reviewerID', 'unixReviewTime'])

#     print(f"\n전처리 완료!")
#     print(f"   최종 리뷰 수: {len(processed_df):,}")
#     print(f"   최종 유저 수: {processed_df['reviewerID'].nunique():,}")
#     print(f"   컬럼: {processed_df.columns.tolist()}")

#     return processed_df


# if __name__ == "__main__":
#     # 경로 설정
#     base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
#     raw_dir = os.path.join(base_dir, 'data', 'raw')
#     output_dir = os.path.join(base_dir, 'data', 'preprocessed')

#     reviews_path = os.path.join(raw_dir, 'Clothing_Shoes_and_Jewelry_5.json.gz')
#     meta_path = os.path.join(raw_dir, 'meta_Clothing_Shoes_and_Jewelry.json.gz')
#     output_path = os.path.join(output_dir, 'clothing_heavy_users.parquet')

#     print("="*70)
#     print("REFLECT-Rec 데이터 전처리 시작")
#     print("="*70)

#     # 1. 데이터 로드
#     df = load_amazon_data(reviews_path, meta_path)

#     # 2. 헤비 유저 필터링
#     df_heavy = filter_heavy_users(df, min_reviews=10)

#     # 3. 전처리
#     df_processed = preprocess_reviews(df_heavy)

#     # 4. 저장
#     print(f"\n저장 중: {output_path}")
#     os.makedirs(output_dir, exist_ok=True)
#     df_processed.to_parquet(output_path, index=False)
#     print(f"✓ 저장 완료!")

#     # 5. 샘플 데이터 확인
#     print(f"\n샘플 데이터 (처음 2개 리뷰):")
#     print(df_processed.head(2))

#     print(f"\n{'='*70}")
#     print("전처리 완료!")
#     print(f"{'='*70}\n")



"""
데이터 전처리 스크립트 (Two-Pass 메모리 최적화 버전)
원본 Amazon Reviews 데이터에서 Heavy Users만 효율적으로 추출

특징:
- Two-Pass 알고리즘: 1차로 유저 카운트 후, 2차로 해당 유저 데이터만 로딩
- Generator(yield)를 사용하여 메모리 사용량 최소화
"""

import gzip
import json
import pandas as pd
from tqdm import tqdm
import os
from collections import defaultdict

def get_heavy_user_set(reviews_path, min_reviews=10):
    """
    [Pass 1] 파일을 스트리밍하며 유저별 리뷰 수를 카운트하고, 
    Heavy User들의 ID Set을 반환합니다.
    """
    print(f"\n[1/4] 유저 리뷰 수 카운트 중 (Pass 1)...")
    user_counts = defaultdict(int)
    
    # 1차 읽기: 오직 ID만 카운트 (속도 빠름, 메모리 적음)
    with gzip.open(reviews_path, 'rt', encoding='utf-8') as f:
        for line in tqdm(f, desc="Counting reviews", mininterval=1.0):
            try:
                line_data = json.loads(line.strip())
                reviewer_id = line_data.get('reviewerID')
                if reviewer_id:
                    user_counts[reviewer_id] += 1
            except:
                continue

    # 조건 만족하는 유저 ID만 Set으로 저장 (검색 속도 O(1))
    heavy_users = {uid for uid, count in user_counts.items() if count >= min_reviews}
    
    print(f"   → 총 발견 유저: {len(user_counts):,}명")
    print(f"   → 헤비 유저(>={min_reviews}회): {len(heavy_users):,}명 선택됨")
    
    return heavy_users

def load_metadata_dict(meta_path):
    """메타데이터를 딕셔너리로 로드"""
    if not meta_path or not os.path.exists(meta_path):
        print("   ! 메타데이터 파일이 없습니다. 스킵합니다.")
        return {}

    print(f"\n[2/4] 메타데이터 로딩 중: {meta_path}")
    meta_dict = {}

    with gzip.open(meta_path, 'rt', encoding='utf-8') as f:
        for line in tqdm(f, desc="Loading metadata", mininterval=1.0):
            try:
                meta = json.loads(line.strip())
                asin = meta.get('asin')
                if asin:
                    meta_dict[asin] = {
                        'brand': meta.get('brand'),
                        'price': meta.get('price'),
                        'category': meta.get('category')
                    }
            except:
                continue

    print(f"   → 메타데이터: {len(meta_dict):,}개 로드됨")
    return meta_dict

def stream_filtered_reviews(reviews_path, meta_dict, heavy_users_set, chunk_size=50000, min_review_length=10):
    """
    [Pass 2] 리뷰 데이터를 다시 읽으면서 헤비 유저 데이터만 추출하여 Yield

    Args:
        reviews_path: 리뷰 데이터 경로
        meta_dict: 메타데이터 딕셔너리
        heavy_users_set: 헤비 유저 ID 집합
        chunk_size: 청크 크기
        min_review_length: 최소 리뷰 텍스트 길이 (짧은 리뷰 필터링)
    """
    print(f"\n[3/4] 헤비 유저 데이터 추출 및 병합 중 (Pass 2)...")

    chunk = []

    with gzip.open(reviews_path, 'rt', encoding='utf-8') as f:
        for line in tqdm(f, desc="Processing data", mininterval=1.0):
            try:
                review = json.loads(line.strip())
                rid = review.get('reviewerID')

                # [핵심 로직] 헤비 유저가 아니면 즉시 건너뜀 (메모리 절약)
                if rid not in heavy_users_set:
                    continue

                # 필수 데이터 추출
                review_text = review.get('reviewText', '')

                # 빈 리뷰 또는 너무 짧은 리뷰 제거 (downstream 중복 필터링 방지)
                if not review_text or len(review_text) < min_review_length:
                    continue

                row = {
                    'reviewerID': rid,
                    'asin': review.get('asin'),
                    'overall': review.get('overall'),
                    'unixReviewTime': review.get('unixReviewTime'),
                    'reviewText': review_text
                }

                # 메타데이터 병합
                asin = row['asin']
                if asin in meta_dict:
                    row.update(meta_dict[asin])

                chunk.append(row)

                # 청크가 가득 차면 yield (메모리에 쌓이지 않게 배출)
                if len(chunk) >= chunk_size:
                    yield pd.DataFrame(chunk)
                    chunk = []

            except json.JSONDecodeError:
                # JSON 파싱 실패 (손상된 데이터)
                continue
            except Exception:
                # 예상치 못한 에러 (로깅 후 계속)
                continue

    # 남은 데이터 처리
    if chunk:
        yield pd.DataFrame(chunk)

if __name__ == "__main__":
    # ---------------------------------------------------------
    # 경로 설정 (Docker 환경 자동 감지)
    # ---------------------------------------------------------
    # Docker 내부인지 확인 (/.dockerenv 파일 존재 여부)
    is_docker = os.path.exists('/.dockerenv')

    if is_docker:
        base_dir = '/app/data'  # Docker 환경
    else:
        # 로컬 환경: 스크립트 기준 상대 경로
        script_dir = os.path.dirname(os.path.abspath(__file__))
        base_dir = os.path.join(script_dir, '..', 'data')

    raw_dir = os.path.join(base_dir, 'raw')
    output_dir = os.path.join(base_dir, 'preprocessed')

    reviews_path = os.path.join(raw_dir, 'Clothing_Shoes_and_Jewelry_5.json.gz')
    meta_path = os.path.join(raw_dir, 'meta_Clothing_Shoes_and_Jewelry.json.gz')
    output_path = os.path.join(output_dir, 'clothing_heavy_users.parquet')

    print(f"[환경] {'Docker 컨테이너' if is_docker else '로컬'}")
    print(f"[데이터 경로] {base_dir}")

    print("="*70)
    print("REFLECT-Rec 데이터 전처리 시작 (Two-Pass Stream)")
    print("="*70)

    # 1. 헤비 유저 식별 (Pass 1)
    heavy_users = get_heavy_user_set(reviews_path, min_reviews=10)
    
    if not heavy_users:
        print("오류: 헤비 유저가 없거나 데이터를 읽지 못했습니다. 경로를 확인하세요.")
        exit(1)

    # 2. 메타데이터 로드
    meta_dict = load_metadata_dict(meta_path)

    # 3. 데이터 추출 및 저장 (Pass 2)
    # 데이터를 메모리에 모두 모으지 않고, 청크 단위로 파일에 '이어쓰기' 하거나 리스트에 모읍니다.
    # 여기서는 결과가 아주 크지 않다고 가정하고 리스트에 모은 뒤 한 번에 저장합니다.
    # (만약 결과물도 수십 GB라면 parquet도 append 모드로 저장해야 합니다)
    
    final_dfs = []
    print("   → 데이터 수집 중...")
    
    # Generator를 순회하며 결과 수집
    for df_chunk in stream_filtered_reviews(reviews_path, meta_dict, heavy_users):
        final_dfs.append(df_chunk)

    if final_dfs:
        print(f"\n[4/4] 데이터 병합 및 저장 중...")
        full_df = pd.concat(final_dfs, ignore_index=True)

        # 정렬
        full_df = full_df.sort_values(['reviewerID', 'unixReviewTime'])

        # 저장
        os.makedirs(output_dir, exist_ok=True)
        full_df.to_parquet(output_path, index=False)

        # 최종 통계 출력
        print(f"\n{'='*70}")
        print(f"전처리 완료!")
        print(f"{'='*70}")
        print(f"최종 데이터 크기: {len(full_df):,} rows")
        print(f"최종 유저 수: {full_df['reviewerID'].nunique():,}명")
        print(f"유저당 평균 리뷰 수: {len(full_df) / full_df['reviewerID'].nunique():.1f}개")

        # 메타데이터 커버리지
        if 'brand' in full_df.columns:
            brand_coverage = (full_df['brand'].notna().sum() / len(full_df)) * 100
            print(f"브랜드 정보 커버리지: {brand_coverage:.1f}%")
        if 'price' in full_df.columns:
            price_coverage = (full_df['price'].notna().sum() / len(full_df)) * 100
            print(f"가격 정보 커버리지: {price_coverage:.1f}%")

        print(f"\n저장 경로: {output_path}")
        print(f"{'='*70}\n")
    else:
        print("경고: 저장할 데이터가 없습니다.")