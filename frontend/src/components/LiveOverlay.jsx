import { useEffect, useRef, useState } from "react";
import { countTokens } from "../api.js";

export default function LiveOverlay({ availableTokens, onLiveCount }) {
  const [text, setText] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const debounceRef = useRef(null);

  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);

    if (!text.trim()) {
      setResult(null);
      onLiveCount(0);
      return;
    }

    debounceRef.current = setTimeout(async () => {
      setLoading(true);
      try {
        const data = await countTokens(text);
        setResult(data);
        onLiveCount(data.token_count);
      } catch {
        setResult(null);
        onLiveCount(0);
      } finally {
        setLoading(false);
      }
    }, 500);

    return () => clearTimeout(debounceRef.current);
  }, [text]);

  const isOverflow = result && result.token_count > availableTokens;

  return (
    <div style={{ marginTop: 24 }}>
      <h3 style={{ margin: "0 0 8px", fontSize: 14, fontWeight: 600, color: "#444" }}>
        Live Overlay
      </h3>
      <p style={{ margin: "0 0 8px", fontSize: 12, color: "#888" }}>
        Paste text to see how much of the remaining context it would consume.
      </p>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="Paste text here…"
        style={{
          width: "100%",
          height: 100,
          padding: "8px 10px",
          border: "1px solid #ddd",
          borderRadius: 6,
          fontSize: 13,
          fontFamily: "monospace",
          resize: "vertical",
          outline: "none",
        }}
      />
      {(result || loading) && (
        <div
          style={{
            marginTop: 6,
            fontSize: 13,
            color: isOverflow ? "#e53935" : "#444",
          }}
        >
          {loading ? (
            "Counting…"
          ) : (
            <>
              <strong>{result.token_count.toLocaleString()}</strong> tokens
              {result.counted_via === "estimate" && (
                <span style={{ marginLeft: 6, fontSize: 11, color: "#f4845f" }}>
                  (estimated)
                </span>
              )}
              {isOverflow && (
                <span style={{ marginLeft: 8, color: "#e53935", fontWeight: 600 }}>
                  — overflow by{" "}
                  {(result.token_count - availableTokens).toLocaleString()} tokens
                </span>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
