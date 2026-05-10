import asyncio
import json
import logging
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from .parsers.claude_parser import parse_claude_context, project_path_to_hash
from .parsers.langfuse_parser import list_traces, parse_trace_context
from .parsers.langgraph_parser import parse_langgraph_context
from .parsers.windsurf_parser import parse_windsurf_context
from .token_counter import count_tokens

logging.basicConfig(level=logging.INFO)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/projects")
async def list_projects():
    home = str(Path.home())
    claude_projects_dir = os.path.join(home, ".claude", "projects")
    projects = []

    if os.path.isdir(claude_projects_dir):
        for name in sorted(os.listdir(claude_projects_dir)):
            if not name.startswith("-"):
                continue
            project_path = _hash_to_path(name)
            if project_path and os.path.isdir(project_path):
                projects.append({
                    "path": project_path,
                    "has_claude": True,
                    "has_windsurf": os.path.isdir(os.path.join(project_path, ".windsurf")),
                })

    return {"projects": projects}


@app.get("/api/claude/context")
async def claude_context(path: str = Query(...)):
    _validate_path(path)
    return await parse_claude_context(path)


@app.get("/api/windsurf/context")
async def windsurf_context(path: str = Query(...)):
    _validate_path(path)
    return await parse_windsurf_context(path)


@app.get("/api/langgraph/context")
async def langgraph_context(
    state_file: str = Query(...),
    ollama_base_url: str = Query("http://localhost:11434"),
):
    if not os.path.isabs(state_file):
        raise HTTPException(400, "state_file must be an absolute path")
    if not os.path.isfile(state_file):
        raise HTTPException(404, f"File not found: {state_file}")
    return await parse_langgraph_context(state_file, ollama_base_url)


@app.get("/api/langgraph/watch")
async def langgraph_watch(
    state_file: str = Query(...),
    ollama_base_url: str = Query("http://localhost:11434"),
):
    """SSE endpoint — streams context updates as the agent writes state.json.

    Emits one event per file change. Closes automatically when the agent
    finishes (streaming=false in the JSON) or the client disconnects.
    """
    if not os.path.isabs(state_file):
        raise HTTPException(400, "state_file must be an absolute path")

    async def event_stream():
        path = Path(state_file)
        last_mtime = 0.0
        try:
            while True:
                await asyncio.sleep(0.5)
                if not path.exists():
                    continue
                mtime = path.stat().st_mtime
                if mtime == last_mtime:
                    continue
                last_mtime = mtime
                try:
                    raw = json.loads(path.read_text())
                except (json.JSONDecodeError, OSError):
                    continue  # file mid-write; retry next tick
                try:
                    data = await parse_langgraph_context(state_file, ollama_base_url)
                    yield f"data: {json.dumps(data)}\n\n"
                except Exception as e:
                    yield f"data: {json.dumps({'error': str(e)})}\n\n"
                    return
                if not raw.get("streaming", False):
                    return  # agent finished; close the stream
        except asyncio.CancelledError:
            pass  # client disconnected

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/langfuse/traces")
async def langfuse_traces(limit: int = Query(20, ge=1, le=100)):
    try:
        traces = await list_traces(limit)
        return {"traces": traces}
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(502, f"Langfuse error: {e}")


@app.get("/api/langfuse/trace/{trace_id}")
async def langfuse_trace(trace_id: str):
    try:
        return await parse_trace_context(trace_id)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(502, f"Langfuse error: {e}")


class CountRequest(BaseModel):
    text: str


@app.post("/api/count-tokens")
async def count_tokens_endpoint(body: CountRequest):
    count, method = await count_tokens(body.text)
    return {"token_count": count, "counted_via": method}


def _validate_path(path: str):
    if not os.path.isabs(path):
        raise HTTPException(400, "path must be absolute")
    if not os.path.isdir(path):
        raise HTTPException(404, f"Directory not found: {path}")


def _hash_to_path(hash_name: str) -> Optional[str]:
    """Reconstruct a filesystem path from a Claude project hash using greedy matching."""
    if not hash_name.startswith("-"):
        return None
    parts = hash_name[1:].split("-")

    def greedy(current: str, remaining: list[str]) -> Optional[str]:
        if not remaining:
            return current
        # Try longest possible component first (handles dir names with dashes)
        for i in range(len(remaining), 0, -1):
            component = "-".join(remaining[:i])
            candidate = os.path.join(current, component)
            if os.path.isdir(candidate):
                result = greedy(candidate, remaining[i:])
                if result is not None:
                    return result
        return None

    return greedy("/", parts)
