import { useEffect, useState } from "react";
import {
  fetchClaudeContext,
  fetchLangGraphContext,
  fetchProjects,
  fetchWindsurfContext,
} from "./api.js";
import ContextBar from "./components/ContextBar.jsx";
import Legend from "./components/Legend.jsx";
import LiveOverlay from "./components/LiveOverlay.jsx";
import Tooltip from "./components/Tooltip.jsx";

export default function App() {
  // ── Project context (Claude / Windsurf) ──────────────────────────────────
  const [projects, setProjects] = useState([]);
  const [projectPath, setProjectPath] = useState("");
  const [activeTab, setActiveTab] = useState("claude");
  const [claudeData, setClaudeData] = useState(null);
  const [windsurfData, setWindsurfData] = useState(null);
  const [scanning, setScanning] = useState(false);
  const [scanError, setScanError] = useState(null);
  const [hoveredSegment, setHoveredSegment] = useState(null);
  const [tooltipAnchor, setTooltipAnchor] = useState(null);
  const [liveTokenCount, setLiveTokenCount] = useState(0);

  // ── LangGraph agent context ───────────────────────────────────────────────
  const [lgStatePath, setLgStatePath] = useState("");
  const [lgOllamaUrl, setLgOllamaUrl] = useState("http://localhost:11434");
  const [lgData, setLgData] = useState(null);
  const [lgLoading, setLgLoading] = useState(false);
  const [lgError, setLgError] = useState(null);
  const [lgHovered, setLgHovered] = useState(null);
  const [lgTooltipAnchor, setLgTooltipAnchor] = useState(null);

  useEffect(() => {
    fetchProjects()
      .then((d) => setProjects(d.projects || []))
      .catch(() => {});
  }, []);

  // ── Project scan ─────────────────────────────────────────────────────────
  const scan = async () => {
    if (!projectPath.trim()) return;
    setScanning(true);
    setScanError(null);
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
        setScanError(claude.reason?.message || "Scan failed");
      }
    } catch (e) {
      setScanError(e.message);
    } finally {
      setScanning(false);
    }
  };

  const onHover = (segment, rect) => {
    setHoveredSegment(segment);
    setTooltipAnchor(rect);
  };

  // ── LangGraph load ────────────────────────────────────────────────────────
  const loadLangGraph = async () => {
    if (!lgStatePath.trim()) return;
    setLgLoading(true);
    setLgError(null);
    setLgData(null);
    try {
      const data = await fetchLangGraphContext(lgStatePath.trim(), lgOllamaUrl.trim());
      setLgData(data);
    } catch (e) {
      setLgError(e.message);
    } finally {
      setLgLoading(false);
    }
  };

  const onLgHover = (segment, rect) => {
    setLgHovered(segment);
    setLgTooltipAnchor(rect);
  };

  const activeData = activeTab === "claude" ? claudeData : windsurfData;
  const hasProjectResults = claudeData || windsurfData;

  return (
    <div style={{ maxWidth: 960, margin: "0 auto", padding: "24px 20px" }}>
      <h1 style={{ margin: "0 0 4px", fontSize: 22, fontWeight: 700 }}>
        Context Visualizer
      </h1>
      <p style={{ margin: "0 0 28px", color: "#666", fontSize: 13 }}>
        Visualize what's consuming your AI tool context window.
      </p>

      {/* ── Section 1: Project context ────────────────────────────────────── */}
      <SectionHeader>Project Context (Claude Code / Windsurf)</SectionHeader>

      <div style={{ display: "flex", gap: 8, marginBottom: 20 }}>
        <input
          list="projects-list"
          value={projectPath}
          onChange={(e) => setProjectPath(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && scan()}
          placeholder="/home/john/github/my-project"
          style={inputStyle}
        />
        <datalist id="projects-list">
          {projects.map((p) => (
            <option key={p.path} value={p.path} />
          ))}
        </datalist>
        <ActionButton onClick={scan} disabled={scanning || !projectPath.trim()}>
          {scanning ? "Scanning…" : "Scan"}
        </ActionButton>
      </div>

      {scanError && <ErrorBanner>{scanError}</ErrorBanner>}

      {hasProjectResults && (
        <>
          <div style={{ display: "flex", gap: 4, marginBottom: 16 }}>
            {[
              { id: "claude", label: "Claude Code", disabled: !claudeData },
              { id: "windsurf", label: "Windsurf", disabled: !windsurfData },
            ].map((tab) => (
              <TabButton
                key={tab.id}
                active={activeTab === tab.id}
                disabled={tab.disabled}
                onClick={() => !tab.disabled && setActiveTab(tab.id)}
              >
                {tab.label}
              </TabButton>
            ))}
          </div>

          {activeData && (
            <>
              {activeData.warning && <WarnBanner>{activeData.warning}</WarnBanner>}
              <ContextBar
                segments={activeData.segments}
                availableTokens={activeData.available_tokens}
                total={activeData.context_window_tokens}
                hoveredId={hoveredSegment?.id}
                onHover={onHover}
                liveTokenCount={liveTokenCount}
              />
              <StatsRow data={activeData} liveTokenCount={liveTokenCount} />
              <Legend
                segments={activeData.segments}
                availableTokens={activeData.available_tokens}
                total={activeData.context_window_tokens}
                liveTokenCount={liveTokenCount}
                onHover={onHover}
                hoveredId={hoveredSegment?.id}
              />
              <LiveOverlay
                availableTokens={activeData.available_tokens}
                onLiveCount={setLiveTokenCount}
              />
            </>
          )}
        </>
      )}

      {/* ── Section 2: LangGraph agent context ───────────────────────────── */}
      <div style={{ borderTop: "1px solid #e0e0e0", marginTop: 40, paddingTop: 32 }}>
        <SectionHeader>Agent Context (LangGraph + Ollama)</SectionHeader>
        <p style={{ margin: "0 0 14px", fontSize: 12, color: "#888" }}>
          Run <code>python langgraph_agent/agent.py</code>, then load the exported{" "}
          <code>state.json</code> to visualize each message's token cost.
        </p>

        <div style={{ display: "flex", gap: 8, marginBottom: 10 }}>
          <input
            value={lgStatePath}
            onChange={(e) => setLgStatePath(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && loadLangGraph()}
            placeholder="/absolute/path/to/langgraph_agent/state.json"
            style={inputStyle}
          />
          <ActionButton onClick={loadLangGraph} disabled={lgLoading || !lgStatePath.trim()}>
            {lgLoading ? "Loading…" : "Load"}
          </ActionButton>
        </div>

        <div style={{ display: "flex", gap: 8, marginBottom: 20, alignItems: "center" }}>
          <label style={{ fontSize: 12, color: "#666", whiteSpace: "nowrap" }}>
            Ollama URL:
          </label>
          <input
            value={lgOllamaUrl}
            onChange={(e) => setLgOllamaUrl(e.target.value)}
            placeholder="http://localhost:11434"
            style={{ ...inputStyle, flex: "0 0 260px", fontSize: 12 }}
          />
          <span style={{ fontSize: 11, color: "#aaa" }}>
            Used for exact token counts via <code>/api/tokenize</code>; falls back to char÷4
          </span>
        </div>

        {lgError && <ErrorBanner>{lgError}</ErrorBanner>}

        {lgData && (
          <>
            <div style={{ marginBottom: 10, fontSize: 13, color: "#555" }}>
              <strong>{lgData.model}</strong> · {lgData.context_window_tokens.toLocaleString()} token context window
              {lgData.timestamp && (
                <span style={{ marginLeft: 12, color: "#aaa", fontSize: 11 }}>
                  {new Date(lgData.timestamp).toLocaleString()}
                </span>
              )}
            </div>
            {lgData.warning && <WarnBanner>{lgData.warning}</WarnBanner>}
            <ContextBar
              segments={lgData.segments}
              availableTokens={lgData.available_tokens}
              total={lgData.context_window_tokens}
              hoveredId={lgHovered?.id}
              onHover={onLgHover}
              liveTokenCount={0}
            />
            <StatsRow data={lgData} />
            <Legend
              segments={lgData.segments}
              availableTokens={lgData.available_tokens}
              total={lgData.context_window_tokens}
              liveTokenCount={0}
              onHover={onLgHover}
              hoveredId={lgHovered?.id}
            />
          </>
        )}
      </div>

      <Tooltip
        segment={hoveredSegment || lgHovered}
        anchorRect={tooltipAnchor || lgTooltipAnchor}
        total={
          hoveredSegment
            ? activeData?.context_window_tokens ?? 200_000
            : lgData?.context_window_tokens ?? 200_000
        }
      />
    </div>
  );
}

// ── Small shared components ───────────────────────────────────────────────────

function SectionHeader({ children }) {
  return (
    <h2 style={{ margin: "0 0 14px", fontSize: 15, fontWeight: 600, color: "#333" }}>
      {children}
    </h2>
  );
}

function StatsRow({ data, liveTokenCount = 0 }) {
  const total = data.context_window_tokens;
  const used = data.total_counted_tokens;
  return (
    <div style={{ display: "flex", justifyContent: "space-between", marginTop: 8, fontSize: 12, color: "#666" }}>
      <span>
        <strong>{used.toLocaleString()}</strong> / {total.toLocaleString()} tokens used (
        {((used / total) * 100).toFixed(1)}%)
      </span>
      <span>
        {data.available_tokens.toLocaleString()} available
        {data.counted_via === "estimate" && (
          <span style={{ marginLeft: 8, color: "#f4845f", fontSize: 11, border: "1px solid #f4845f", borderRadius: 3, padding: "1px 5px" }}>
            estimated
          </span>
        )}
        {data.counted_via === "ollama" && (
          <span style={{ marginLeft: 8, color: "#6abf69", fontSize: 11, border: "1px solid #6abf69", borderRadius: 3, padding: "1px 5px" }}>
            ollama
          </span>
        )}
      </span>
    </div>
  );
}

function ErrorBanner({ children }) {
  return (
    <div style={{ padding: "10px 14px", background: "#fff0f0", border: "1px solid #fcc", borderRadius: 6, color: "#c00", fontSize: 13, marginBottom: 16 }}>
      {children}
    </div>
  );
}

function WarnBanner({ children }) {
  return (
    <div style={{ padding: "8px 12px", background: "#fff8e1", border: "1px solid #ffe082", borderRadius: 6, fontSize: 12, color: "#795548", marginBottom: 12 }}>
      ⚠ {children}
    </div>
  );
}

function ActionButton({ children, onClick, disabled }) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      style={{ padding: "8px 20px", background: "#4f86c6", color: "#fff", border: "none", borderRadius: 6, fontSize: 13, fontWeight: 600, opacity: disabled ? 0.6 : 1 }}
    >
      {children}
    </button>
  );
}

function TabButton({ children, active, disabled, onClick }) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      style={{
        padding: "6px 16px",
        border: "1px solid",
        borderColor: active ? "#4f86c6" : "#ddd",
        borderRadius: 6,
        background: active ? "#4f86c6" : "#fff",
        color: active ? "#fff" : disabled ? "#bbb" : "#444",
        fontSize: 13,
        fontWeight: active ? 600 : 400,
        cursor: disabled ? "not-allowed" : "pointer",
      }}
    >
      {children}
    </button>
  );
}

const inputStyle = {
  flex: 1,
  padding: "8px 12px",
  border: "1px solid #ccc",
  borderRadius: 6,
  fontSize: 13,
  fontFamily: "monospace",
  outline: "none",
};
