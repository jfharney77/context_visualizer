import Segment from "./Segment.jsx";

const TOTAL = 200_000;

export default function ContextBar({
  segments,
  availableTokens,
  hoveredId,
  onHover,
  liveTokenCount,
}) {
  const liveAvailable = Math.max(0, availableTokens - (liveTokenCount || 0));
  const isOverflow = liveTokenCount > availableTokens;

  return (
    <div
      style={{
        display: "flex",
        width: "100%",
        height: 40,
        borderRadius: 6,
        overflow: "hidden",
        boxShadow: "0 1px 4px rgba(0,0,0,0.15)",
      }}
    >
      {segments.map((seg) => (
        <Segment
          key={seg.id}
          segment={seg}
          total={TOTAL}
          onHover={onHover}
          isHovered={hoveredId === seg.id}
        />
      ))}

      {/* Available space */}
      {liveAvailable > 0 && (
        <div
          style={{
            flex: `0 0 ${(liveAvailable / TOTAL) * 100}%`,
            backgroundColor: "#e8e8e8",
            height: "100%",
          }}
        />
      )}

      {/* Live overlay segment */}
      {liveTokenCount > 0 && (
        <Segment
          segment={{
            id: "__live__",
            label: "Live overlay",
            token_count: Math.min(liveTokenCount, availableTokens),
            char_count: 0,
            color: isOverflow ? "#e53935" : "#ff6b35",
            is_estimated: false,
            file_path: null,
          }}
          total={TOTAL}
          onHover={onHover}
          isHovered={hoveredId === "__live__"}
          isLive
        />
      )}
    </div>
  );
}
