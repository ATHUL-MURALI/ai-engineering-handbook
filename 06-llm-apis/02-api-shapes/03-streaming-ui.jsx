/**
 * React 19 streaming chat UI for 03-streaming-server.py
 *
 * Setup:
 *   npm create vite@latest ui -- --template react
 *   cd ui && npm install && npm run dev
 *   drop this file in src/ and render <StreamingChat /> from App.jsx
 *
 * Key ideas:
 *  - fetch + ReadableStream (not EventSource) so we can POST and abort
 *  - buffer deltas with requestAnimationFrame: one setState per token makes
 *    React the bottleneck at high token rates
 *  - AbortController for cancellation -> stops upstream token spend
 *  - partial text must be able to coexist with an error state
 */

import { useCallback, useEffect, useRef, useState } from "react";

const API = "http://localhost:8000";

/** Parses an SSE byte stream into {event, data} objects. */
async function* parseSSE(response) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    // frames are separated by a blank line
    let split;
    while ((split = buffer.indexOf("\n\n")) !== -1) {
      const frame = buffer.slice(0, split);
      buffer = buffer.slice(split + 2);
      if (frame.startsWith(":")) continue; // heartbeat comment

      let event = "message";
      const dataLines = [];
      for (const line of frame.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
      }
      if (dataLines.length) {
        yield { event, data: JSON.parse(dataLines.join("\n")) };
      }
    }
  }
}

export default function StreamingChat() {
  const [question, setQuestion] = useState("Explain B-tree indexes in 5 bullets.");
  const [text, setText] = useState("");
  const [status, setStatus] = useState("idle"); // idle | streaming | done | error
  const [error, setError] = useState(null);
  const [usage, setUsage] = useState(null);

  const abortRef = useRef(null);
  const pendingRef = useRef("");
  const frameRef = useRef(0);

  /** Flush buffered deltas at most once per animation frame. */
  const scheduleFlush = useCallback(() => {
    if (frameRef.current) return;
    frameRef.current = requestAnimationFrame(() => {
      frameRef.current = 0;
      const chunk = pendingRef.current;
      pendingRef.current = "";
      if (chunk) setText((prev) => prev + chunk);
    });
  }, []);

  useEffect(() => () => {
    abortRef.current?.abort();
    if (frameRef.current) cancelAnimationFrame(frameRef.current);
  }, []);

  const send = useCallback(async () => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setText("");
    setError(null);
    setUsage(null);
    setStatus("streaming");

    try {
      const res = await fetch(`${API}/chat?q=${encodeURIComponent(question)}`, {
        signal: controller.signal,
        headers: { Accept: "text/event-stream" },
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);

      for await (const { event, data } of parseSSE(res)) {
        if (event === "delta") {
          pendingRef.current += data.text;
          scheduleFlush();
        } else if (event === "done") {
          setUsage(data);
          setStatus("done");
        } else if (event === "error") {
          setError(data.message);
          setStatus("error"); // partial text stays on screen
        }
      }
      setStatus((s) => (s === "streaming" ? "done" : s));
    } catch (err) {
      if (err.name === "AbortError") return; // user cancelled: not an error
      setError(err.message);
      setStatus("error");
    }
  }, [question, scheduleFlush]);

  const stop = () => abortRef.current?.abort();

  return (
    <div style={{ maxWidth: 680, margin: "2rem auto", fontFamily: "system-ui" }}>
      <h2>Streaming chat</h2>

      <textarea
        value={question}
        onChange={(e) => setQuestion(e.target.value)}
        rows={3}
        style={{ width: "100%", padding: 8, fontFamily: "inherit" }}
      />

      <div style={{ display: "flex", gap: 8, margin: "8px 0" }}>
        <button onClick={send} disabled={status === "streaming"}>
          {status === "streaming" ? "Streaming…" : "Send"}
        </button>
        <button onClick={stop} disabled={status !== "streaming"}>
          Stop
        </button>
        <span style={{ marginLeft: "auto", color: "#666", fontSize: 13 }}>
          {status}
          {usage && ` · ${usage.output_tokens} out / ${usage.input_tokens} in`}
        </span>
      </div>

      <pre
        style={{
          whiteSpace: "pre-wrap",
          background: "#f6f6f7",
          padding: 12,
          borderRadius: 8,
          minHeight: 120,
        }}
      >
        {text}
        {status === "streaming" && <span style={{ opacity: 0.5 }}>▌</span>}
      </pre>

      {/* An error can arrive AFTER partial text. Show both. */}
      {error && (
        <p style={{ color: "#b00020" }}>
          Stream failed: {error}
          {text && " (partial answer above)"}
        </p>
      )}
    </div>
  );
}
