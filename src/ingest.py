from pathlib import Path
from typing import List
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import Chroma

from src.settings import RAW_DIR, CHROMA_DIR, EMBED_MODEL

def load_pdfs(pdf_paths: List[Path]):
    docs = []
    for p in pdf_paths:
        loader = PyPDFLoader(str(p))
        pages = loader.load()
        for page in pages:
            # メタデータにsourceとpageを明示的に設定
            page.metadata["source"] = p.name
            if "page" not in page.metadata:
                page.metadata["page"] = 0  # デフォルト値
        docs.extend(pages)
    return docs

def main():
    pdfs = list(RAW_DIR.glob("*.pdf"))
    if not pdfs:
        print(f"[!] {RAW_DIR} にPDFがありません。入れてから再実行してください。")
        return

    print(f"[+] PDF {len(pdfs)}件を読み込みます…")
    docs = load_pdfs(pdfs)

    print("[+] テキストを分割します…（chunk_size=1000, overlap=150）")
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
    splits = splitter.split_documents(docs)

    print("[+] 埋め込みを作成 & Chromaへ保存します…")
    embeddings = OpenAIEmbeddings(model=EMBED_MODEL)
    vectordb = Chroma.from_documents(
        documents=splits,
        embedding=embeddings,
        persist_directory=str(CHROMA_DIR),
        collection_name="pdfs",
    )
    vectordb.persist()
    print(f"[✓] 完了：{CHROMA_DIR} に保存しました。")

if __name__ == "__main__":
    main()
