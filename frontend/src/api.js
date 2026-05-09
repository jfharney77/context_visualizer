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
