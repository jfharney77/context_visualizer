const MIN_PX = 2;

export default function Segment({ segment, total, onHover, isHovered, isLive }) {
  const pct = (segment.token_count / total) * 100;

  return (
    <div
      title={segment.label}
      onMouseEnter={(e) => onHover(segment, e.currentTarget.getBoundingClientRect())}
      onMouseLeave={() => onHover(null, null)}
      style={{
        flex: `0 0 max(${MIN_PX}px, ${pct}%)`,
        backgroundColor: segment.color,
        height: "100%",
        transition: "opacity 0.15s",
        opacity: isHovered ? 0.75 : 1,
        outline: isLive ? "2px dashed #ff6b35" : "none",
        outlineOffset: -2,
        cursor: "pointer",
      }}
    />
  );
}
