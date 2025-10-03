import streamlit as st
from pathlib import Path
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag_chain import build_rag_chain, add_docs_to_vectorstore
from src.settings import RAW_DIR

st.set_page_config(page_title="PDF RAG Assistant", page_icon="📄")
st.title("📄 PDFから答えるAIアシスタント")
st.caption("アップロード or data/raw のPDFに基づいて回答します。")

uploaded = st.file_uploader("PDFをアップロード（任意。複数可）", type=["pdf"], accept_multiple_files=True)
if uploaded:
    new_docs = []
    temp_dir = RAW_DIR / "uploaded"
    temp_dir.mkdir(parents=True, exist_ok=True)
    for f in uploaded:
        save_path = temp_dir / f.name
        with open(save_path, "wb") as out:
            out.write(f.read())
        loader = PyPDFLoader(str(save_path))
        new_docs.extend(loader.load())
    if new_docs:
        splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
        splits = splitter.split_documents(new_docs)
        add_docs_to_vectorstore(splits)
        st.success(f"{len(uploaded)}件のPDFをベクトルDBに追加しました。")

@st.cache_resource
def get_chain():
    return build_rag_chain()

chain = get_chain()

question = st.text_input("質問を入力してください：", placeholder="例）このPDFの結論は？")
if st.button("答える") or question:
    if not question.strip():
        st.warning("質問を入力してください。")
    else:
        with st.spinner("考え中…"):
            answer = chain.invoke(question)
        st.markdown("### 回答")
        st.write(answer)

st.markdown("---")
st.markdown("**使い方メモ**")
st.markdown(
    "- 初回は `data/raw/` にPDFを入れてから `python src/ingest.py` を実行\n"
    "- その後 `streamlit run src/app.py` でUIを起動\n"
    "- 画面からPDFを追加すると、既存のベクトルDBに追加入力されます"
)
