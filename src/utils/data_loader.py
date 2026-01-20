import pandas as pd
import gzip
import json
import os
from tqdm import tqdm

class AmazonDataLoader:
    def __init__(self, raw_path, processed_path, chunk_size=100000):
        self.raw_path = raw_path
        self.processed_path = processed_path
        self.chunk_size = chunk_size
        os.makedirs(self.processed_path, exist_ok=True)

    def parse_in_chunks(self, path):
        """압축된 JSON을 청크 단위로 읽어 데이터프레임으로 변환"""
        with gzip.open(path, 'rb') as f:
            chunk = []
            for i, line in enumerate(f):
                chunk.append(json.loads(line))
                if (i + 1) % self.chunk_size == 0:
                    yield pd.DataFrame(chunk)
                    chunk = []
            if chunk:
                yield pd.DataFrame(chunk)

    def preprocess_category(self, review_file, meta_file, category_name):
        print(f"Filtering Heavy Users from {review_file}...")
        
        # 1. 헤비 유저 ID 먼저 파악 (메모리 절약을 위해 ID만 수집)
        user_counts = {}
        with gzip.open(os.path.join(self.raw_path, review_file), 'rb') as f:
            for line in tqdm(f, desc="Counting user reviews"):
                uid = json.loads(line)['reviewerID']
                user_counts[uid] = user_counts.get(uid, 0) + 1
        
        # 최소 10건 이상 리뷰를 남긴 유저만 타겟 (성찰 연구에 적합)
        target_users = {uid for uid, count in user_counts.items() if count >= 10}
        print(f"Targeting {len(target_users)} heavy users.")

        # 2. 타겟 유저 데이터만 추출하여 병합
        processed_chunks = []
        for df_chunk in tqdm(self.parse_in_chunks(os.path.join(self.raw_path, review_file)), desc="Extracting Target Reviews"):
            # 필요한 컬럼만 남기고 타겟 유저만 필터링
            filtered_chunk = df_chunk[df_chunk['reviewerID'].isin(target_users)]
            filtered_chunk = filtered_chunk[['reviewerID', 'asin', 'overall', 'unixReviewTime']]
            processed_chunks.append(filtered_chunk)
        
        final_reviews = pd.concat(processed_chunks)
        print(f"Extracted {len(final_reviews)} reviews from heavy users.")

        # 3. 메타데이터 결합 (메타데이터는 상대적으로 작으므로 한 번에 로드 가능)
        print("Loading and Merging Metadata...")
        meta_list = []
        with gzip.open(os.path.join(self.raw_path, meta_file), 'rb') as f:
            for line in f:
                d = json.loads(line)
                # 필요한 정보만 추출 (브랜드, 가격, 카테고리)
                meta_list.append({
                    'asin': d.get('asin'),
                    'brand': d.get('brand'),
                    'price': d.get('price'),
                    'category': str(d.get('category', []))
                })
        meta_df = pd.DataFrame(meta_list)
        
        merged_df = pd.merge(final_reviews, meta_df, on='asin', how='inner')
        merged_df = merged_df.sort_values(['reviewerID', 'unixReviewTime'])

        # 4. Parquet 저장
        output_file = os.path.join(self.processed_path, f"{category_name}_heavy_users.parquet")
        merged_df.to_parquet(output_file, index=False)
        print(f"Success! Saved to {output_file}")
        
        return merged_df