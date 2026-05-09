# Context Visualizer — Implementation Plan

## Context

The user wants a local web app that visualizes what's consuming space in AI tool context windows (Claude Code and Windsurf). The visualization is a horizontal stacked bar representing the full context window (200k tokens), with colored slices for each injected component (CLAUDE.md, skills, rules, memories, etc.), token counts, and percentages. There's also a "live overlay" feature where the user can paste arbitrary text to see how much of the remaining context it would consume.

The project directory `/home/john/github/context_visualizer/` is an empty git repo — everything gets created fresh.

---

## Architecture

**Backend**: Python FastAPI (port 8000)  
**Frontend**: React + Vite (port 5173)  
**Token counting**: Anthropic SDK `client.messages.count_tokens()` with char/4 fallback  
**No database** — in-process TTLCache keyed by content SHA256

---

## Project Structure

```
context_visualizer/
├── backend/
│   ├── main.py
│   ├── token_counter.py
│   ├── cache.py
│   ├── parsers/
│   │   ├── __init__.py
│   │   ├── claude_parser.py
│   │   └── windsurf_parser.py
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── api.js
│       └── components/
│           ├── ContextBar.jsx
│           ├── Segment.jsx
│           ├── Legend.jsx
│           ├── Tooltip.jsx
│           └── LiveOverlay.jsx
├── scripts/
│   ├── start_backend.sh
│   ├── start_frontend.sh
│   └── start_all.sh
├── logs/          (gitignored)
└── .gitignore
```

---

## API Endpoints

| Method | Route | Purpose |
|--------|-------|---------|
| GET | `/api/projects` | List projects with Claude/.windsurf config |
| GET | `/api/claude/context?path=...` | Scan Claude config, return segment breakdown |
| GET | `/api/windsurf/context?path=...` | Scan Windsurf config, return segment breakdown |
| POST | `/api/count-tokens` | Count tokens in pasted text |

**Shared response envelope** (Claude + Windsurf context endpoints):
```json
{
  "tool": "claude",
  "project_path": "/home/john/github/wikimania",
  "context_window_tokens": 200000,
  "segments": [
    {
      "id": "global_claude_md",
      "label": "CLAUDE.md (global)",
      "category": "config",
      "token_count": 312,
      "char_count": 1382,
      "file_path": "/home/john/.claude/CLAUDE.md",
      "color": "#4f86c6",
      "is_estimated": false
    }
  ],
  "total_counted_tokens": 45000,
  "available_tokens": 155000,
  "counted_via": "anthropic_api",
  "warning": null
}
```

---

## Claude Parser Logic (`backend/parsers/claude_parser.py`)

Segment order (what gets injected and in what order):

1. **System prompt** — fixed 2500 token estimate, color `#9e9e9e`, `is_estimated: true`
2. **Global CLAUDE.md** (`~/.claude/CLAUDE.md`) — color `#4f86c6`
3. **Global skills** — parse CLAUDE.md for skill references matching `` `~/.claude/skills/<name>/SKILL.md` ``, read each SKILL.md; cycle through 8-color palette
4. **Local CLAUDE.md** (`<project>/.claude/CLAUDE.md` if exists) — color `#2e86ab`
5. **Local skills** (`<project>/.claude/skills/*/SKILL.md`) — color `#a23b72`
6. **Local rules** (`<project>/.claude/rules/*.md`) — color `#f18f01`
7. **Memory files** (`~/.claude/projects/<hash>/memory/*.md`) — color `#c73e1d`
8. **Conversation history** — read last 8KB of most recent `.jsonl` in project dir, extract `usage.input_tokens` from last assistant turn; fallback to line count × 50; color `#5c4033`

**Project hash conversion**: `/home/john/github/wikimania` → `-home-john-github-wikimania`  
**Symlinks**: resolve with `os.path.realpath()` before reading; skip broken symlinks with a warning log  
**JSONL reading**: use `file.seek(-8192, 2)` to avoid loading large files fully

---

## Windsurf Parser Logic (`backend/parsers/windsurf_parser.py`)

Segment order:

1. **System prompt** — fixed 2000 token estimate, color `#9e9e9e`, `is_estimated: true`
2. **Global rules** (`~/.codeium/windsurf/memories/global_rules.md`) — color `#4f86c6`; include even if 0 bytes
3. **MCP config** (`~/.codeium/windsurf/mcp_config.json`) — count tokens of entire JSON file; label each server by name — color `#7b4f9e`
4. **Project rules** (`<project>/.windsurf/rules/*.md`) — one segment per file, color `#2e86ab`
5. **Project skills** (`<project>/.windsurf/skills/*/SKILL.md`) — color `#a23b72`

**Note**: `~/.codeium/windsurf/cascade/*.pb` files are binary protobuf with no public schema — do NOT attempt to parse. Include `"warning": "Windsurf conversation history cannot be parsed (binary protobuf format)"` in API response.

---

## Token Counting (`backend/token_counter.py`)

```python
# Primary: Anthropic SDK
result = client.messages.count_tokens(
    model="claude-sonnet-4-5",
    messages=[{"role": "user", "content": text}]
)
# token_count = result.input_tokens

# Fallback (no API key): len(text) // 4
```

- Cache: `TTLCache(maxsize=500, ttl=300)` keyed by `SHA256(content)` — not by path
- Concurrency: call all segments via `asyncio.gather` (run sync Anthropic call in executor) so per-project scan completes in one round trip
- Mark `counted_via = "anthropic_api"` or `"estimate"` in response

---

## Frontend Visualization

**Approach**: Pure CSS flexbox stacked bar — no charting library.

```jsx
<div style={{ display: 'flex', width: '100%', height: 40, borderRadius: 4, overflow: 'hidden' }}>
  {segments.map(seg => (
    <Segment key={seg.id} segment={seg} total={200000} />
  ))}
  <AvailableSegment tokens={availableTokens} total={200000} />
</div>
```

Each segment: `width: ${(token_count / total) * 100}%`, `backgroundColor: color`, min 2px if non-zero.

**Tooltip**: absolutely positioned, flips leftward when near right viewport edge (detect via `getBoundingClientRect()`).

**Live Overlay** (`LiveOverlay.jsx`):
- Textarea debounced 500ms → `POST /api/count-tokens`
- Adds a live segment (color `#ff6b35`, dashed border) **after** the available segment
- Available segment shrinks accordingly; turns red if overflow

**State in App.jsx** (plain `useState`/`useEffect`, no Redux):
```js
{ activeTab, projectPath, claudeData, windsurfData, loading, error,
  hoveredSegmentId, liveText, liveTokenCount, liveLoading }
```

**CORS**: `vite.config.js` proxies `/api` → `http://localhost:8000`

---

## Color Palette

| Category | Color |
|----------|-------|
| System prompt estimate | `#9e9e9e` |
| Global CLAUDE.md / global config | `#4f86c6` |
| Skills (cycling 8 colors) | `#f4845f` `#e8c547` `#6abf69` `#7b4f9e` `#2e86ab` `#a23b72` `#f18f01` `#44bba4` |
| Local CLAUDE.md | `#2e86ab` |
| Memory files | `#c73e1d` |
| Rules | `#f18f01` |
| Conversation history | `#5c4033` |
| Available (remaining) | `#e8e8e8` |
| Live overlay | `#ff6b35` |

---

## Key Risks and Mitigations

| Risk | Mitigation |
|------|-----------|
| No ANTHROPIC_API_KEY | Fallback to char/4 estimate; show "(estimated)" badge in UI |
| JSONL files up to 2.8MB | Seek to last 8KB only; never read full file |
| Windsurf .pb files unparseable | Skip; return warning in API response |
| Symlinked skills (e.g. composio-cli) | `os.path.realpath()` before read; skip broken symlinks |
| Project hash → path ambiguity | Reconstruct path and verify with `os.path.exists()` |
| Tooltip near right viewport edge | Detect overflow with `getBoundingClientRect()`, flip direction |
| TTLCache thread safety | Run Anthropic SDK in asyncio executor; keep all cache access on event loop |

---

## Implementation Sequence

1. `backend/requirements.txt` + `.env.example`
2. `backend/cache.py`
3. `backend/token_counter.py`
4. `backend/parsers/claude_parser.py`
5. `backend/parsers/windsurf_parser.py`
6. `backend/main.py` (4 routes)
7. `frontend/` scaffold (package.json, vite.config.js, index.html)
8. `frontend/src/api.js`
9. `frontend/src/components/Segment.jsx` + `Tooltip.jsx`
10. `frontend/src/components/ContextBar.jsx`
11. `frontend/src/components/Legend.jsx`
12. `frontend/src/components/LiveOverlay.jsx`
13. `frontend/src/App.jsx`
14. `scripts/start_all.sh` (+ start_backend.sh, start_frontend.sh)
15. `.gitignore`

---

## Verification

1. Start backend: `cd backend && uvicorn main:app --reload`
2. Start frontend: `cd frontend && npm run dev`
3. Open `http://localhost:5173`
4. Select project `/home/john/github/token_center` (has both Claude config and `.windsurf/` dir)
5. Verify Claude tab shows: system prompt, global CLAUDE.md, skill slices (graphify should be largest), any memory files
6. Switch to Windsurf tab: verify project rules from `.windsurf/rules/*.md` appear
7. Paste a sample text in Live Overlay → verify token count appears and segment renders
8. Verify "(estimated)" badge appears if `ANTHROPIC_API_KEY` not set in `.env`
