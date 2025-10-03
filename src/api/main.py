from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
import os
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

# 既存のRAGと設定を再利用
from src.rag_chain import build_rag_chain, add_docs_to_vectorstore, get_retriever, format_docs, contextualize_question
from src.settings import CHAT_MODEL
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import StrOutputParser
from src.settings import RAW_DIR

app = FastAPI(title="RAG PDF API")

# フロント（将来のReact等）からのアクセスを許可（ローカルのみ）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# サーバ起動時に一度だけRAGチェーンを用意
CHAIN = build_rag_chain()

class Msg(BaseModel):
    role: str  # "user" | "assistant"
    content: str

class QueryIn(BaseModel):
    question: str
    history: Optional[List[Msg]] = []  # ← 履歴を受け取る

class SourceItem(BaseModel):
    source: str
    page: Optional[int] = None
    snippet: str

class QueryOut(BaseModel):
    answer: str
    sources: list[SourceItem] = []

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/query", response_model=QueryOut)
def query(q: QueryIn):
    question = q.question.strip()
    history = [{"role": m.role, "content": m.content} for m in (q.history or [])]

    if not question:
        raise HTTPException(status_code=400, detail="question is empty")

    # 1) 履歴を使って質問を自己完結化
    standalone = contextualize_question(history, question)

    # 2) 検索（retriever）
    retriever = get_retriever(k=3)
    docs = retriever.get_relevant_documents(standalone)

    # 3) コンテキストを整形
    ctx = format_docs(docs)

    # 4) 回答生成（履歴もプロンプトに入れる）
    hist_text = "\n".join([f"{'ユーザー' if h['role']=='user' else 'アシスタント'}: {h['content']}" for h in history[-8:]]) or "（なし）"
    prompt = ChatPromptTemplate.from_messages([
        ("system", "あなたはPDFの内容から正確に回答するアシスタントです。"
                   "わからない場合は推測せず『わかりません』と答えてください。"),
        ("human",
         "## 会話履歴\n{history}\n\n"
         "## 検索コンテキスト\n{context}\n\n"
         "## 質問\n{q}")
    ])
    llm = ChatOpenAI(model=CHAT_MODEL, temperature=0)
    answer = (prompt | llm | StrOutputParser()).invoke({"history": hist_text, "context": ctx, "q": standalone})

    # 5) 出典を返す
    def short(text: str, n=180):
        t = " ".join(text.split())
        return (t[:n] + "…") if len(t) > n else t
    items = []
    for d in docs:
        items.append(SourceItem(
            source=d.metadata.get("source", ""),
            page=d.metadata.get("page", None),
            snippet=short(d.page_content)
        ))
    return {"answer": answer, "sources": items}

@app.post("/upload")
async def upload(files: List[UploadFile] = File(...)):
    if not files:
        raise HTTPException(status_code=400, detail="no files given")

    new_docs = []
    temp_dir = RAW_DIR / "uploaded"
    temp_dir.mkdir(parents=True, exist_ok=True)

    for f in files:
        if not f.filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail=f"Not a PDF: {f.filename}")
        dest = temp_dir / f.filename
        dest.write_bytes(await f.read())
        loader = PyPDFLoader(str(dest))
        new_docs.extend(loader.load())

    if new_docs:
        splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
        splits = splitter.split_documents(new_docs)
        add_docs_to_vectorstore(splits)

    return {"added_files": [f.filename for f in files]}

# コンテナ内で /app/web_dist にViteのビルド物を置く予定
WEB_DIST_DIR = os.getenv("WEB_DIST_DIR", "web_dist")

if os.path.isdir(WEB_DIST_DIR):
    # フロントを / で配信（/docs や /health はそのまま生きます）
    app.mount("/", StaticFiles(directory=WEB_DIST_DIR, html=True), name="web")
