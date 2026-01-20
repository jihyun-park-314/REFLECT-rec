from utils.data_loader import AmazonDataLoader

def main():
    print("--- [REFLECT-Rec] Data Preprocessing Start ---")
    
    loader = AmazonDataLoader(
        raw_path='./data/raw',
        processed_path='./data/preprocessed'
    )
    
    # 1. Clothing & Sports 데이터 전처리
    # 우선 하나씩 진행하며 데이터 구조를 파악합니다.
    print("Processing Clothing Category...")
    df_clothing = loader.preprocess_category(
        'Clothing_Shoes_and_Jewelry_5.json.gz',
        'meta_Clothing_Shoes_and_Jewelry.json.gz',
        'clothing'
    )
    
    print(f"Total processed records: {len(df_clothing)}")
    print(df_clothing.head())
    
    print("--- Preprocessing Completed ---")

if __name__ == "__main__":
    main()