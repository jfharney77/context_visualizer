import asyncio
import json
import logging
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)

CONTEXT_WINDOW_DEFAULTS = {
    "llama3.2": 131_072,
    "llama3.1": 131_072,
    "llama3": 8_192,
    "mistral": 32_768,
    "mistral-nemo": 131_072,
    "qwen2.5": 32_768,
    "phi3": 131_072,
    "phi3.5": 131_072,
    "gemma2": 8_192,
    # Cerebras
    "gpt-oss-120b": 128_000,
    # OpenAI
    "gpt-4o": 128_000,
    "gpt-4o-mini": 128_000,
    "gpt-4-turbo": 128_000,
    "gpt-3.5-turbo": 16_385,
}

ROLE_COLORS = {
    "system": "#9e9e9e",
    "human": "#4f86c6",
    "ai": "#6abf69",
    "tool": "#f18f01",
}
AI_TOOL_CALL_COLOR = "#a23b72"


async def _count_ollama(text: str, model: str, base_url: str) -> tuple[int, str]:
    if not text.strip():
        return 0, "estimate"
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.post(
                f"{base_url}/api/tokenize",
                json={"model": model, "prompt": text},
            )
            data = r.json()
            if "tokens" in data:
                return len(data["tokens"]), "ollama"
    except Exception:
        pass
    return len(text) // 4, "estimate"


async def parse_langgraph_context(
    state_file: str,
    ollama_base_url: str = "http://localhost:11434",
) -> dict:
    data = json.loads(Path(state_file).read_text())

    model = data.get("model", "unknown")
    context_window = data.get(
        "context_window_tokens",
        CONTEXT_WINDOW_DEFAULTS.get(model, 128_000),
    )
    messages = data.get("messages", [])
    streaming = data.get("streaming", False)

    entries = []
    for i, msg in enumerate(messages):
        role = msg.get("role", "unknown")
        content = msg.get("content") or ""
        tool_calls = msg.get("tool_calls") or []
        tool_name = msg.get("tool_name")

        parts = [content] if content.strip() else []
        if tool_calls:
            parts.append(json.dumps(tool_calls))
        full_text = "\n".join(parts)

        if role == "tool":
            label = f"Tool result: {tool_name or 'unknown'}"
            color = ROLE_COLORS["tool"]
        elif role == "ai" and tool_calls:
            names = ", ".join(tc["name"] for tc in tool_calls)
            label = f"AI → {names}"
            color = AI_TOOL_CALL_COLOR
        else:
            label = role.capitalize()
            color = ROLE_COLORS.get(role, "#888888")

        entries.append({
            "id": f"msg_{i}_{role}",
            "label": label,
            "category": role,
            "color": color,
            "char_count": len(full_text),
            "file_path": None,
            "preview": full_text[:300],
            "_text": full_text,
        })

    # Count all segments concurrently via Ollama tokenize (falls back to char/4)
    methods: set[str] = set()
    if entries:
        counts = await asyncio.gather(*[
            _count_ollama(e["_text"], model, ollama_base_url)
            for e in entries
        ])
        for entry, (count, method) in zip(entries, counts):
            entry["token_count"] = count
            entry["is_estimated"] = method != "ollama"
            methods.add(method)
            del entry["_text"]

    counted_via = "ollama" if "ollama" in methods else "estimate"
    total = sum(e.get("token_count", 0) for e in entries)

    return {
        "tool": "langgraph",
        "model": model,
        "state_file": state_file,
        "context_window_tokens": context_window,
        "segments": entries,
        "total_counted_tokens": total,
        "available_tokens": max(0, context_window - total),
        "counted_via": counted_via,
        "warning": None,
        "streaming": streaming,
    }
