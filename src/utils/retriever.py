# src/utils/retriever.py

import os
from dotenv import load_dotenv
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import AzureOpenAIEmbeddings
from langchain_community.vectorstores import FAISS

load_dotenv()

# 파일 상단에 기준 경로 정의
current_file_path = os.path.dirname(os.path.abspath(__file__))
# retriever.py가 src/utils/에 있으므로, 두 단계 올라가야 프로젝트 루트입니다.f
project_root = os.path.abspath(os.path.join(current_file_path, "../../"))
data_path = os.path.join(project_root, "data")
save_path = os.path.join(project_root, "faiss_index")

# 3. 임베딩 모델 설정 (Azure OpenAI 사용)
embeddings = AzureOpenAIEmbeddings(
    azure_deployment=os.getenv("AOAI_DEPLOY_EMBED_3_LARGE"),
    #api_version=os.getenv("AOAI_API_VERSION")
    api_key=os.getenv("AOAI_API_KEY"),           # 명시적으로 전달
    azure_endpoint=os.getenv("AOAI_ENDPOINT"),    # 명시적으로 전달
    api_version=os.getenv("AOAI_API_VERSION", "2024-02-15-preview")
    )

# [2] 임베딩 모델 설정
#embeddings = AzureOpenAIEmbeddings(
#    azure_deployment=os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT_NAME"),
#    openai_api_version=os.getenv("AZURE_OPENAI_API_VERSION")
#)

def create_vector_db():
    documents = []
    print(f"[*] 데이터 확인 경로: {data_path}")
    
    if not os.path.exists(data_path):
        os.makedirs(data_path)
        print(f"[*] '{data_path}' 폴더가 없어 새로 생성했습니다.")
        # 빈 벡터 DB 반환
        vector_db = FAISS.from_documents([], embeddings)
        vector_db.save_local(save_path)
        return vector_db

    for file in os.listdir(data_path):
        if file.endswith(".pdf"):
            loader = PyPDFLoader(os.path.join(data_path, file))
            documents.extend(loader.load())
    
    if not documents:
        print("PDF 파일을 찾을 수 없습니다. 빈 벡터 DB를 생성합니다.")
        vector_db = FAISS.from_documents([], embeddings)
        vector_db.save_local(save_path)
        return vector_db

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=100
    )
    splits = text_splitter.split_documents(documents)

    print(f"총 {len(splits)}개의 조각을 벡터화합니다. 배치 처리를 시작합니다...")
    
    batch_size = 100 
    initial_batch = splits[:batch_size]
    vector_db = FAISS.from_documents(initial_batch, embeddings)

    for i in range(batch_size, len(splits), batch_size):
        batch = splits[i : i + batch_size]
        vector_db.add_documents(batch)
        print(f"진행 상황: {min(i + batch_size, len(splits))}/{len(splits)} 완료")

    vector_db.save_local(save_path)   # ← 상대 경로 대신 save_path 사용
    print(f"벡터 DB가 '{save_path}' 폴더에 성공적으로 저장되었습니다.")
    return vector_db


def get_retriever():
    if not os.path.exists(save_path):
        create_vector_db()
        
    try:
        vector_db = FAISS.load_local(
            save_path, 
            embeddings, 
            allow_dangerous_deserialization=True
        )
        retriever = vector_db.as_retriever(
            search_type="mmr",
            search_kwargs={"k": 5, "fetch_k": 20, "lambda_mult": 0.5}
        )
        return retriever
    except Exception as e:
        print(f"[!] 리트리버 로드 실패: {e}")
        vector_db = FAISS.from_documents([], embeddings)
        return vector_db.as_retriever(search_kwargs={"k": 1})    

if __name__ == "__main__":
    create_vector_db()