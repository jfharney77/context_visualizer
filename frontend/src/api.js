const BASE = "/api";

async function request(url, options) {
  const r = await fetch(url, options);
  if (!r.ok) {
    const text = await r.text();
    throw new Error(text || `HTTP ${r.status}`);
  }
  return r.json();
}

export const fetchProjects = () => request(`${BASE}/projects`);

export const fetchClaudeContext = (path) =>
  request(`${BASE}/claude/context?path=${encodeURIComponent(path)}`);

export const fetchWindsurfContext = (path) =>
  request(`${BASE}/windsurf/context?path=${encodeURIComponent(path)}`);

export const countTokens = (text) =>
  request(`${BASE}/count-tokens`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });

export const fetchLangGraphContext = (stateFile, ollamaBaseUrl) => {
  const params = new URLSearchParams({ state_file: stateFile });
  if (ollamaBaseUrl) params.set("ollama_base_url", ollamaBaseUrl);
  return request(`${BASE}/langgraph/context?${params}`);
};

export const fetchLangfuseTraces = (limit = 20) =>
  request(`${BASE}/langfuse/traces?limit=${limit}`);

export const fetchLangfuseTrace = (traceId) =>
  request(`${BASE}/langfuse/trace/${encodeURIComponent(traceId)}`);

/**
 * Open an SSE stream that fires onUpdate(data) each time state.json changes.
 * Calls onDone(errorMsg?) when the stream closes (agent finished or error).
 * Returns a stop() function to cancel early.
 */
export const watchLangGraph = (stateFile, ollamaBaseUrl, onUpdate, onDone) => {
  const params = new URLSearchParams({ state_file: stateFile });
  if (ollamaBaseUrl) params.set("ollama_base_url", ollamaBaseUrl);
  const es = new EventSource(`${BASE}/langgraph/watch?${params}`);

  es.onmessage = (e) => {
    const data = JSON.parse(e.data);
    if (data.error) {
      es.close();
      onDone?.(data.error);
      return;
    }
    onUpdate(data);
    if (!data.streaming) {
      es.close();
      onDone?.();
    }
  };

  es.onerror = () => {
    es.close();
    onDone?.("Connection lost");
  };

  return () => es.close();
};
