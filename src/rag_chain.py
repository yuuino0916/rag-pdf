from typing import List
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough

from src.settings import CHROMA_DIR, CHAT_MODEL, EMBED_MODEL

def get_vectorstore():
    embeddings = OpenAIEmbeddings(model=EMBED_MODEL)
    return Chroma(
        embedding_function=embeddings,
        persist_directory=str(CHROMA_DIR),
        collection_name="pdfs",
    )

def get_retriever(k: int = 3):
    vs = get_vectorstore()
    # MMR: 類似度と多様性のバランスを取り、重複を減らす
    return vs.as_retriever(
        search_type="mmr",
        search_kwargs={"k": k, "fetch_k": 15, "lambda_mult": 0.5},
    )

def format_docs(docs: List[Document], per_doc_limit: int = 700) -> str:
    parts = []
    for d in docs:
        page = d.metadata.get("page", "")
        source = d.metadata.get("source", "")
        text = " ".join(d.page_content.split())
        if len(text) > per_doc_limit:
            text = text[:per_doc_limit] + "…"
        parts.append(f"[page {page}] {source}\n{text}")
    return "\n\n---\n\n".join(parts)

def build_rag_chain():
    retriever = get_retriever(k=3)
    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "あなたはPDFの内容から正確に回答するアシスタントです。"
         "わからない場合は推測せず『わかりません』と答えてください。"),
        ("human",
         "次のコンテキストを使って、質問に答えてください。\n"
         "### コンテキスト\n{context}\n\n### 質問\n{question}")
    ])
    llm = ChatOpenAI(model=CHAT_MODEL, temperature=0)
    chain = (
        {"context": retriever | format_docs, "question": RunnablePassthrough()}
        | prompt
        | llm
        | StrOutputParser()
    )
    return chain

def contextualize_question(history: list[dict], question: str, model_name: str = None) -> str:
    """
    履歴（[{role:'user'|'assistant', content:'...'}...]）と現在の質問から、
    自己完結した質問文に言い換える。
    """
    # モデルは settings.CHAT_MODEL を既定値に（未指定なら）
    from src.settings import CHAT_MODEL
    llm = ChatOpenAI(model=model_name or CHAT_MODEL, temperature=0)

    # 履歴を文字列に整形
    hist = []
    for m in history[-8:]:  # 直近8発だけ使う（長すぎ防止）
        who = "ユーザー" if m.get("role") == "user" else "アシスタント"
        hist.append(f"{who}: {m.get('content','')}")
    hist_text = "\n".join(hist) if hist else "（なし）"

    prompt = ChatPromptTemplate.from_messages([
        ("system", "あなたは会話履歴を踏まえて、曖昧なフォローアップ質問を自己完結質問に書き直す補助エージェントです。"
                   "事実は捏造せず、履歴に無い固有名は推測しないでください。"),
        ("human", "会話履歴:\n{history}\n\n現在の質問:\n{q}\n\n"
                  "タスク: 現在の質問を会話履歴を反映した自己完結質問に書き直してください。出力は質問文のみ。")
    ])
    chain = prompt | llm
    rewritten = chain.invoke({"history": hist_text, "q": question}).content.strip()
    return rewritten

def add_docs_to_vectorstore(docs: List[Document]):
    vs = get_vectorstore()
    vs.add_documents(docs)
    vs.persist()
