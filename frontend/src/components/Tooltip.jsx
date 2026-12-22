import { useEffect, useRef, useState } from "react";

const TOOLTIP_WIDTH = 260;

export default function Tooltip({ segment, anchorRect, total = 200_000 }) {
  const ref = useRef(null);
  const [pos, setPos] = useState({ top: 0, left: 0 });

  useEffect(() => {
    if (!anchorRect) return;
    const top = anchorRect.bottom + window.scrollY + 6;
    const idealLeft = anchorRect.left + window.scrollX;
    const left =
      idealLeft + TOOLTIP_WIDTH > window.innerWidth
        ? anchorRect.right + window.scrollX - TOOLTIP_WIDTH
        : idealLeft;
    setPos({ top, left });
  }, [anchorRect]);

  if (!segment || !anchorRect) return null;

  const pct = ((segment.token_count / total) * 100).toFixed(2);

  return (
    <div
      ref={ref}
      style={{
        position: "absolute",
        top: pos.top,
        left: pos.left,
        width: TOOLTIP_WIDTH,
        background: "#1a1a1a",
        color: "#eee",
        borderRadius: 6,
        padding: "10px 12px",
        fontSize: 12,
        lineHeight: 1.6,
        zIndex: 9999,
        pointerEvents: "none",
        boxShadow: "0 4px 12px rgba(0,0,0,0.3)",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 4 }}>
        <span
          style={{
            display: "inline-block",
            width: 10,
            height: 10,
            borderRadius: "50%",
            background: segment.color,
            flexShrink: 0,
          }}
        />
        <strong style={{ fontSize: 13 }}>{segment.label}</strong>
      </div>
      <div>Tokens: {segment.token_count.toLocaleString()} ({pct}%)</div>
      {segment.usage && (
        <div style={{ color: "#bbb" }}>
          <div>Cache read: {segment.usage.cache_read_input_tokens.toLocaleString()}</div>
          <div>Cache written: {segment.usage.cache_creation_input_tokens.toLocaleString()}</div>
          <div>Uncached: {segment.usage.input_tokens.toLocaleString()}</div>
          <div style={{ fontSize: 11, color: "#999" }}>(whole last-turn prompt, files included)</div>
        </div>
      )}
      {segment.char_count > 0 && (
        <div>Characters: {segment.char_count.toLocaleString()}</div>
      )}
      {segment.is_estimated && (
        <div style={{ color: "#f4845f", marginTop: 2 }}>⚠ estimated</div>
      )}
      {segment.file_path && (
        <div style={{ marginTop: 4, fontSize: 11, color: "#aaa", wordBreak: "break-all" }}>
          {segment.file_path}
        </div>
      )}
      {segment.preview && (
        <div
          style={{
            marginTop: 6,
            padding: "4px 6px",
            background: "#2a2a2a",
            borderRadius: 3,
            fontSize: 11,
            color: "#bbb",
            fontFamily: "monospace",
            whiteSpace: "pre-wrap",
            wordBreak: "break-all",
            maxHeight: 80,
            overflow: "hidden",
          }}
        >
          {segment.preview.length > 200
            ? segment.preview.slice(0, 200) + "…"
            : segment.preview}
        </div>
      )}
    </div>
  );
}
