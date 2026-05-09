import { useEffect, useRef, useState } from "react";
import { fetchClaudeContext, fetchProjects, fetchWindsurfContext } from "./api.js";
import ContextBar from "./components/ContextBar.jsx";
import Legend from "./components/Legend.jsx";
import LiveOverlay from "./components/LiveOverlay.jsx";
import Tooltip from "./components/Tooltip.jsx";

const TOTAL = 200_000;

export default function App() {
  const [projects, setProjects] = useState([]);
  const [projectPath, setProjectPath] = useState("");
  const [activeTab, setActiveTab] = useState("claude");
  const [claudeData, setClaudeData] = useState(null);
  const [windsurfData, setWindsurfData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [hoveredSegment, setHoveredSegment] = useState(null);
  const [tooltipAnchor, setTooltipAnchor] = useState(null);
  const [liveTokenCount, setLiveTokenCount] = useState(0);

  useEffect(() => {
    fetchProjects()
      .then((d) => setProjects(d.projects || []))
      .catch(() => {});
  }, []);

  const scan = async () => {
    if (!projectPath.trim()) return;
    setLoading(true);
    setError(null);
    setClaudeData(null);
    setWindsurfData(null);
    setLiveTokenCount(0);
    try {
      const [claude, windsurf] = await Promise.allSettled([
        fetchClaudeContext(projectPath.trim()),
        fetchWindsurfContext(projectPath.trim()),
      ]);
      if (claude.status === "fulfilled") setClaudeData(claude.value);
      if (windsurf.status === "fulfilled") setWindsurfData(windsurf.value);
      if (claude.status === "rejected" && windsurf.status === "rejected") {
        setError(claude.reason?.message || "Scan failed");
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const onHover = (segment, rect) => {
    setHoveredSegment(segment);
    setTooltipAnchor(rect);
  };

  const activeData = activeTab === "claude" ? claudeData : windsurfData;
  const hasResults = claudeData || windsurfData;

  return (
    <div style={{ maxWidth: 900, margin: "0 auto", padding: "24px 20px" }}>
      <h1 style={{ margin: "0 0 4px", fontSize: 22, fontWeight: 700 }}>
        Context Visualizer
      </h1>
      <p style={{ margin: "0 0 20px", color: "#666", fontSize: 13 }}>
        Visualize what's consuming your AI tool context window.
      </p>

      {/* Project input */}
      <div style={{ display: "flex", gap: 8, marginBottom: 20 }}>
        <input
          list="projects-list"
          value={projectPath}
          onChange={(e) => setProjectPath(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && scan()}
          placeholder="/home/john/github/my-project"
          style={{
            flex: 1,
            padding: "8px 12px",
            border: "1px solid #ccc",
            borderRadius: 6,
            fontSize: 13,
            fontFamily: "monospace",
            outline: "none",
          }}
        />
        <datalist id="projects-list">
          {projects.map((p) => (
            <option key={p.path} value={p.path} />
          ))}
        </datalist>
        <button
          onClick={scan}
          disabled={loading || !projectPath.trim()}
          style={{
            padding: "8px 20px",
            background: "#4f86c6",
            color: "#fff",
            border: "none",
            borderRadius: 6,
            fontSize: 13,
            fontWeight: 600,
            opacity: loading || !projectPath.trim() ? 0.6 : 1,
          }}
        >
          {loading ? "Scanning…" : "Scan"}
        </button>
      </div>

      {error && (
        <div
          style={{
            padding: "10px 14px",
            background: "#fff0f0",
            border: "1px solid #fcc",
            borderRadius: 6,
            color: "#c00",
            fontSize: 13,
            marginBottom: 16,
          }}
        >
          {error}
        </div>
      )}

      {hasResults && (
        <>
          {/* Tabs */}
          <div style={{ display: "flex", gap: 4, marginBottom: 16 }}>
            {[
              { id: "claude", label: "Claude Code", disabled: !claudeData },
              { id: "windsurf", label: "Windsurf", disabled: !windsurfData },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => !tab.disabled && setActiveTab(tab.id)}
                disabled={tab.disabled}
                style={{
                  padding: "6px 16px",
                  border: "1px solid",
                  borderColor: activeTab === tab.id ? "#4f86c6" : "#ddd",
                  borderRadius: 6,
                  background: activeTab === tab.id ? "#4f86c6" : "#fff",
                  color: activeTab === tab.id ? "#fff" : tab.disabled ? "#bbb" : "#444",
                  fontSize: 13,
                  fontWeight: activeTab === tab.id ? 600 : 400,
                  cursor: tab.disabled ? "not-allowed" : "pointer",
                }}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {activeData && (
            <>
              {/* Warning banner */}
              {activeData.warning && (
                <div
                  style={{
                    padding: "8px 12px",
                    background: "#fff8e1",
                    border: "1px solid #ffe082",
                    borderRadius: 6,
                    fontSize: 12,
                    color: "#795548",
                    marginBottom: 12,
                  }}
                >
                  ⚠ {activeData.warning}
                </div>
              )}

              {/* Bar */}
              <ContextBar
                segments={activeData.segments}
                availableTokens={activeData.available_tokens}
                hoveredId={hoveredSegment?.id}
                onHover={onHover}
                liveTokenCount={liveTokenCount}
              />

              {/* Stats row */}
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  marginTop: 8,
                  fontSize: 12,
                  color: "#666",
                }}
              >
                <span>
                  <strong>{activeData.total_counted_tokens.toLocaleString()}</strong> /{" "}
                  {TOTAL.toLocaleString()} tokens used (
                  {((activeData.total_counted_tokens / TOTAL) * 100).toFixed(1)}%)
                </span>
                <span>
                  {activeData.available_tokens.toLocaleString()} available
                  {activeData.counted_via === "estimate" && (
                    <span
                      style={{
                        marginLeft: 8,
                        color: "#f4845f",
                        fontSize: 11,
                        border: "1px solid #f4845f",
                        borderRadius: 3,
                        padding: "1px 5px",
                      }}
                    >
                      estimated
                    </span>
                  )}
                </span>
              </div>

              {/* Legend */}
              <Legend
                segments={activeData.segments}
                availableTokens={activeData.available_tokens}
                liveTokenCount={liveTokenCount}
                onHover={onHover}
                hoveredId={hoveredSegment?.id}
              />

              {/* Live overlay */}
              <LiveOverlay
                availableTokens={activeData.available_tokens}
                onLiveCount={setLiveTokenCount}
              />
            </>
          )}
        </>
      )}

      <Tooltip segment={hoveredSegment} anchorRect={tooltipAnchor} />
    </div>
  );
}
