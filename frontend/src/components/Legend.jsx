const TOTAL = 200_000;

export default function Legend({ segments, availableTokens, liveTokenCount, onHover, hoveredId }) {
  const allItems = [
    ...segments,
    {
      id: "__available__",
      label: "Available",
      token_count: Math.max(0, availableTokens - (liveTokenCount || 0)),
      color: "#e8e8e8",
      is_estimated: false,
    },
    ...(liveTokenCount > 0
      ? [{
          id: "__live__",
          label: "Live overlay",
          token_count: liveTokenCount,
          color: liveTokenCount > availableTokens ? "#e53935" : "#ff6b35",
          is_estimated: false,
        }]
      : []),
  ];

  return (
    <div style={{ marginTop: 16 }}>
      {allItems.map((item) => {
        const pct = ((item.token_count / TOTAL) * 100).toFixed(1);
        return (
          <div
            key={item.id}
            onMouseEnter={(e) =>
              item.id !== "__available__" &&
              onHover(item, e.currentTarget.getBoundingClientRect())
            }
            onMouseLeave={() => onHover(null, null)}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 8,
              padding: "4px 6px",
              borderRadius: 4,
              background: hoveredId === item.id ? "#eef" : "transparent",
              cursor: item.id === "__available__" ? "default" : "pointer",
            }}
          >
            <span
              style={{
                display: "inline-block",
                width: 12,
                height: 12,
                borderRadius: 2,
                background: item.color,
                border: item.id === "__available__" ? "1px solid #ccc" : "none",
                flexShrink: 0,
              }}
            />
            <span style={{ flex: 1, color: "#444" }}>{item.label}</span>
            <span style={{ color: "#888", fontSize: 12 }}>
              {item.token_count.toLocaleString()} tokens
            </span>
            <span
              style={{
                color: "#aaa",
                fontSize: 11,
                width: 50,
                textAlign: "right",
              }}
            >
              {pct}%
            </span>
            {item.is_estimated && (
              <span
                style={{
                  fontSize: 10,
                  color: "#f4845f",
                  background: "#fff3ef",
                  border: "1px solid #f4845f",
                  borderRadius: 3,
                  padding: "0 4px",
                }}
              >
                est
              </span>
            )}
          </div>
        );
      })}
    </div>
  );
}
