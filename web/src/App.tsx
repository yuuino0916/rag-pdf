import { useState } from "react";
import type React from "react";
import type { DragEvent } from "react";

const API_BASE = "http://127.0.0.1:8000";

type SourceItem = { source: string; page?: number | null; snippet: string };
type Message = { role: "user" | "assistant"; content: string; sources?: SourceItem[] };

export default function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState("");
  const [uploading, setUploading] = useState(false);
  const [thinking, setThinking] = useState(false);
  const [isDragging, setIsDragging] = useState(false);

  // ===== Helpers =====
  const ask = async () => {
    const q = question.trim();
    if (!q) return;
    setMessages((m) => [...m, { role: "user", content: q }]);
    setQuestion("");
    setThinking(true);
    try {
      const res = await fetch(`${API_BASE}/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: q,
          history: messages.map((m) => ({ role: m.role, content: m.content })),
        }),
      });
      if (!res.ok) throw new Error((await res.text()) || "Query failed");
      const data: { answer: string; sources?: SourceItem[] } = await res.json();
      setMessages((m) => [
        ...m,
        { role: "assistant", content: data.answer, sources: data.sources || [] },
      ]);
    } catch (e: any) {
      setMessages((m) => [
        ...m,
        { role: "assistant", content: `エラー: ${e.message}` },
      ]);
    } finally {
      setThinking(false);
    }
  };

  const uploadFiles = async (files: FileList | File[]) => {
    if (!files || (files as any).length === 0) return;
    const form = new FormData();
    const list: File[] = Array.isArray(files as any)
      ? (files as File[])
      : Array.from(files as FileList);
    list.forEach((f) => form.append("files", f));
    setUploading(true);
    try {
      const res = await fetch(`${API_BASE}/upload`, { method: "POST", body: form });
      if (!res.ok) throw new Error((await res.text()) || "Upload failed");
      const data = await res.json();
      setMessages((m) => [
        ...m,
        { role: "assistant", content: `📁 ${data.message || `PDFを追加しました（${list.length}件）。`}` },
      ]);
    } catch (e: any) {
      setMessages((m) => [
        ...m,
        { role: "assistant", content: `アップロード失敗: ${e.message}` },
      ]);
    } finally {
      setUploading(false);
    }
  };

  // Drag & Drop
  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    uploadFiles(e.dataTransfer.files);
  };
  const handleDragOver = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(true);
  };
  const handleDragLeave = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
  };

  return (
    <div style={styles.page}>
      {/* Header */}
      <header style={styles.header}>
        <h1 style={styles.title}>📄 PDF RAG Assistant</h1>
        <div style={styles.actions}>
          <a href={`${API_BASE}/docs`} target="_blank" rel="noreferrer" style={styles.linkBtn}>API /docs</a>
          <a href={`${API_BASE}/health`} target="_blank" rel="noreferrer" style={styles.linkBtn}>/health</a>
        </div>
      </header>

      {/* Dropzone + Upload */}
      <section style={styles.card}>
        <div
          onDrop={handleDrop}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          style={{
            ...styles.dropzone,
            borderColor: isDragging ? "rgba(148, 197, 255, 0.9)" : "rgba(255,255,255,0.2)",
            background: isDragging ? "rgba(148, 197, 255, 0.08)" : "transparent",
          }}
        >
          {uploading ? "📤 アップロード中…" : "📁 ここにPDFをドラッグ＆ドロップ"}
        </div>

        <div style={{ display: "flex", gap: 12, alignItems: "center", justifyContent: "space-between" }}>
          <label style={styles.primaryBtn}>
            PDFを選ぶ
            <input
              type="file"
              accept="application/pdf"
              multiple
              style={{ display: "none" }}
              onChange={(e) => e.target.files && uploadFiles(e.target.files)}
            />
          </label>
          <small style={{ opacity: 0.8 }}>回答の下に「出典（ファイル/ページ/抜粋）」を表示します。</small>
        </div>
      </section>

      {/* Messages */}
      <section style={styles.chatWrap}>
        {messages.length === 0 ? (
          <div style={{ opacity: 0.7, textAlign: "center", padding: "32px 0" }}>
            PDFをアップロードして、下の入力欄から質問してください。
          </div>
        ) : (
          messages.map((m, i) => (
            <div key={i} style={{ ...styles.msgRow, justifyContent: m.role === "user" ? "flex-end" : "flex-start" }}>
              <div
                style={{
                  ...styles.bubble,
                  ...(m.role === "user" ? styles.bubbleUser : styles.bubbleAi),
                }}
              >
                <div style={styles.msgHeader}>
                  <strong>{m.role === "user" ? "あなた" : "AI"}</strong>
                </div>
                <div style={styles.msgBody}>{m.content}</div>

                {m.role === "assistant" && m.sources && m.sources.length > 0 && (
                  <details style={styles.sources}>
                    <summary style={styles.sourceSummary}>📚 出典（{m.sources.length}）</summary>
                    <ol style={styles.sourceList}>
                      {m.sources.map((s, idx) => (
                        <li key={idx}>
                          <code style={styles.sourceCode}>
                            {s.source}{typeof s.page === "number" ? ` (p.${s.page})` : ""}
                          </code>
                          <div style={{ opacity: 0.9, marginTop: 4, lineHeight: 1.5 }}>{s.snippet}</div>
                        </li>
                      ))}
                    </ol>
                  </details>
                )}
              </div>
            </div>
          ))
        )}
      </section>

      {/* Composer */}
      <section style={styles.composer}>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && ask()}
          placeholder="PDFの内容について質問してください"
          style={styles.input}
        />
        <button onClick={ask} disabled={thinking || !question.trim()} style={styles.sendBtn}>
          送信
        </button>
      </section>

      {thinking && <div style={styles.thinking}>考え中…</div>}
    </div>
  );
}

/* ===== “色は変えずに”見た目を整えるスタイル ===== */
const styles: Record<string, React.CSSProperties> = {
  page: {
    maxWidth: 920,
    margin: "32px auto",
    padding: "0 20px 80px",
    fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif",
    lineHeight: 1.6,
  },
  header: {
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    marginBottom: 16,
  },
  title: {
    margin: 0,
    fontSize: 32,
    letterSpacing: 0.2,
  },
  actions: { display: "flex", gap: 8 },
  linkBtn: {
    padding: "8px 10px",
    borderRadius: 8,
    border: "1px solid rgba(255,255,255,0.2)",
    textDecoration: "none",
  },
  card: {
    border: "1px solid rgba(255,255,255,0.15)",
    borderRadius: 14,
    padding: 16,
    marginBottom: 16,
    boxShadow: "0 6px 18px rgba(0,0,0,0.15)",
  },
  dropzone: {
    border: "2px dashed",
    borderRadius: 12,
    padding: 28,
    textAlign: "center" as const,
    marginBottom: 12,
    transition: "all .2s ease",
    userSelect: "none" as const,
  },
  primaryBtn: {
    display: "inline-block",
    border: "1px solid rgba(255,255,255,0.2)",
    borderRadius: 10,
    padding: "10px 14px",
    cursor: "pointer",
    userSelect: "none" as const,
  },
  chatWrap: {
    border: "1px solid rgba(255,255,255,0.15)",
    borderRadius: 14,
    padding: 12,
    minHeight: 300,
    boxShadow: "0 6px 18px rgba(0,0,0,0.15)",
    background: "transparent",
  },
  msgRow: {
    display: "flex",
    margin: "12px 0",
  },
  bubble: {
    maxWidth: "80%",
    padding: "12px 14px",
    borderRadius: 12,
    border: "1px solid rgba(255,255,255,0.12)",
    boxShadow: "0 4px 14px rgba(0,0,0,0.12)",
    whiteSpace: "pre-wrap" as const,
    wordBreak: "break-word" as const,
  },
  bubbleAi: {
    marginRight: "auto",
  },
  bubbleUser: {
    marginLeft: "auto",
  },
  msgHeader: { marginBottom: 6, opacity: 0.9 },
  msgBody: { fontSize: 16, lineHeight: 1.65 },
  sources: {
    marginTop: 10,
    paddingTop: 8,
    borderTop: "1px dashed rgba(255,255,255,0.2)",
  },
  sourceSummary: {
    cursor: "pointer",
    userSelect: "none" as const,
    outline: "none",
  },
  sourceList: { margin: "8px 0 0 18px" },
  sourceCode: { fontSize: 12, opacity: 0.9 },
  composer: {
    position: "sticky" as const,
    bottom: 0,
    marginTop: 16,
    display: "flex",
    gap: 10,
    paddingTop: 12,
    background: "transparent",
  },
  input: {
    flex: 1,
    padding: "12px 14px",
    borderRadius: 10,
    border: "1px solid rgba(255,255,255,0.25)",
    fontSize: 16,
  },
  sendBtn: {
    padding: "12px 18px",
    borderRadius: 10,
    border: "1px solid rgba(255,255,255,0.25)",
    cursor: "pointer",
  },
  thinking: {
    position: "fixed",
    right: 16,
    bottom: 16,
    padding: "10px 12px",
    borderRadius: 10,
    border: "1px solid rgba(255,255,255,0.25)",
    boxShadow: "0 4px 10px rgba(0,0,0,0.18)",
    backdropFilter: "blur(6px)",
  },
};
