import json
import os
from typing import Optional

import httpx

LANGFUSE_HOST = os.getenv("LANGFUSE_HOST", "http://localhost:3000")
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")

CONTEXT_WINDOWS: dict[str, int] = {
    "qwen2.5": 32_768,
    "qwen2.5-coder": 32_768,
    "llama3.2": 131_072,
    "llama3.1": 131_072,
    "llama3": 8_192,
    "mistral": 32_768,
    "mistral-nemo": 131_072,
    "phi3": 131_072,
    "phi3.5": 131_072,
    "gemma2": 8_192,
    "gemma3": 131_072,
    "deepseek-r1": 65_536,
    "gpt-4o": 128_000,
    "gpt-4o-mini": 128_000,
    "gpt-4-turbo": 128_000,
    "gpt-3.5-turbo": 16_385,
    "claude-opus-4": 200_000,
    "claude-sonnet-4": 200_000,
    "claude-haiku-4": 200_000,
    "claude-3-5-sonnet": 200_000,
    "claude-3-5-haiku": 200_000,
    "claude-3-opus": 200_000,
}

ROLE_COLORS = {
    "system": "#9e9e9e",
    "user": "#4f86c6",
    "human": "#4f86c6",
    "assistant": "#6abf69",
    "ai": "#6abf69",
    "tool": "#f18f01",
    "function": "#f18f01",
}
AI_TOOL_CALL_COLOR = "#a23b72"

ROLE_LABELS = {
    "system": "System",
    "user": "Human",
    "human": "Human",
    "assistant": "AI",
    "ai": "AI",
    "tool": "Tool result",
    "function": "Tool result",
}


def _check_config():
    if not LANGFUSE_PUBLIC_KEY or not LANGFUSE_SECRET_KEY:
        raise ValueError(
            "LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY must be set in backend/.env"
        )


def _resolve_context_window(model: str) -> int:
    bare = model.split(":")[0].lower() if model else ""
    return CONTEXT_WINDOWS.get(bare, 128_000)


def _extract_text(content) -> str:
    """Flatten message content to a plain string."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict):
                parts.append(block.get("text") or block.get("content") or "")
            else:
                parts.append(str(block))
        return " ".join(p for p in parts if p)
    return str(content) if content else ""


def _lc_role(class_id: list[str]) -> str:
    """Map a LangChain serialized class ID to a role string."""
    name = class_id[-1] if class_id else ""
    return {
        "SystemMessage": "system",
        "HumanMessage": "human",
        "AIMessage": "ai",
        "ToolMessage": "tool",
        "FunctionMessage": "function",
    }.get(name, "unknown")


def _parse_message(m: dict) -> Optional[dict]:
    """Convert one raw message dict (any format) to {role, content, tool_calls}."""
    if not isinstance(m, dict):
        return None

    # LangChain serialized format: {"lc": 1, "type": "constructor", ...}
    if m.get("lc") == 1:
        role = _lc_role(m.get("id", []))
        kwargs = m.get("kwargs", {})
        content = _extract_text(kwargs.get("content", ""))
        tool_calls = (
            kwargs.get("tool_calls")
            or kwargs.get("additional_kwargs", {}).get("tool_calls")
            or []
        )
        return {"role": role, "content": content, "tool_calls": tool_calls or []}

    # Standard OpenAI / Anthropic format: {"role": "...", "content": "..."}
    role = m.get("role") or m.get("type") or "unknown"
    content = _extract_text(m.get("content", ""))
    tool_calls = m.get("tool_calls") or []
    return {"role": role, "content": content, "tool_calls": tool_calls}


def _extract_messages(generation: dict) -> list[dict]:
    """Pull the full message list out of a Langfuse generation observation."""
    inp = generation.get("input")
    out = generation.get("output")
    messages: list[dict] = []

    # ── Parse input ──────────────────────────────────────────────────────────
    if isinstance(inp, list):
        # May be [[msg, msg, ...]] (LangChain wraps in extra list) or [msg, msg, ...]
        flat = inp[0] if (inp and isinstance(inp[0], list)) else inp
        for m in flat:
            parsed = _parse_message(m)
            if parsed:
                messages.append(parsed)

    elif isinstance(inp, dict):
        # {"messages": [...]} or {"input": [...]}
        raw = inp.get("messages") or inp.get("input") or []
        flat = raw[0] if (raw and isinstance(raw[0], list)) else raw
        for m in flat:
            parsed = _parse_message(m)
            if parsed:
                messages.append(parsed)

    # ── Parse output (the AI's final reply) ──────────────────────────────────
    if out is None:
        return messages

    if isinstance(out, str):
        messages.append({"role": "assistant", "content": out, "tool_calls": []})
        return messages

    if isinstance(out, dict):
        # LangChain generations wrapper: {"generations": [[{text, message}]]}
        gens = out.get("generations")
        if gens and isinstance(gens, list) and gens[0]:
            g = gens[0][0] if isinstance(gens[0], list) else gens[0]
            msg_raw = g.get("message")
            if msg_raw:
                parsed = _parse_message(msg_raw)
                if parsed:
                    messages.append(parsed)
                    return messages
            content = g.get("text", "")
            messages.append({"role": "assistant", "content": content, "tool_calls": []})
            return messages

        # Plain {role, content}
        parsed = _parse_message(out)
        if parsed:
            messages.append(parsed)

    return messages


def _build_segments(messages: list[dict], exact_total: int) -> tuple[list[dict], int, str]:
    """Convert messages to context bar segments.

    If Langfuse gave us an exact prompt token count, scale the char/4 estimates
    proportionally so the bar reflects the true total.
    """
    segments = []
    for i, msg in enumerate(messages):
        role = msg.get("role", "unknown")
        content = msg.get("content") or ""
        tool_calls = msg.get("tool_calls") or []

        parts = [content] if content.strip() else []
        if tool_calls:
            parts.append(json.dumps(tool_calls))
        full_text = "\n".join(parts)

        if role in ("tool", "function"):
            tool_name = msg.get("tool_name") or msg.get("name") or ""
            label = f"Tool result{': ' + tool_name if tool_name else ''}"
            color = ROLE_COLORS["tool"]
        elif role in ("assistant", "ai") and tool_calls:
            names = []
            for tc in tool_calls:
                names.append(
                    tc.get("function", {}).get("name")
                    or tc.get("name")
                    or "tool"
                )
            label = f"AI → {', '.join(names)}"
            color = AI_TOOL_CALL_COLOR
        else:
            label = ROLE_LABELS.get(role, role.capitalize())
            color = ROLE_COLORS.get(role, "#888888")

        segments.append({
            "id": f"msg_{i}_{role}",
            "label": label,
            "category": role,
            "color": color,
            "char_count": len(full_text),
            "file_path": None,
            "preview": full_text[:300],
            "token_count": max(1, len(full_text) // 4),
            "is_estimated": True,
        })

    estimated_total = sum(s["token_count"] for s in segments)

    if exact_total > 0 and estimated_total > 0:
        scale = exact_total / estimated_total
        for s in segments:
            s["token_count"] = max(1, round(s["token_count"] * scale))
            s["is_estimated"] = False
        total = exact_total
        counted_via = "langfuse"
    else:
        total = estimated_total
        counted_via = "estimate"

    return segments, total, counted_via


async def list_traces(limit: int = 20) -> list[dict]:
    _check_config()
    async with httpx.AsyncClient(
        auth=(LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY), timeout=10
    ) as client:
        r = await client.get(
            f"{LANGFUSE_HOST}/api/public/traces",
            params={"limit": limit, "orderBy": "timestamp.DESC"},
        )
        r.raise_for_status()
        data = r.json()

    result = []
    for t in data.get("data", []):
        result.append({
            "id": t["id"],
            "name": t.get("name") or "unnamed",
            "timestamp": t.get("timestamp"),
            "latency": t.get("latency"),  # ms
            "total_cost": t.get("totalCost"),
        })
    return result


async def parse_trace_context(trace_id: str) -> dict:
    _check_config()
    async with httpx.AsyncClient(
        auth=(LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY), timeout=15
    ) as client:
        r = await client.get(f"{LANGFUSE_HOST}/api/public/traces/{trace_id}")
        r.raise_for_status()
        trace = r.json()

    observations = trace.get("observations") or []

    generations = sorted(
        [o for o in observations if o.get("type") == "GENERATION"],
        key=lambda o: o.get("startTime", ""),
    )

    if not generations:
        return {
            "tool": "langfuse",
            "trace_id": trace_id,
            "trace_name": trace.get("name") or "unnamed",
            "model": "unknown",
            "context_window_tokens": 128_000,
            "segments": [],
            "total_counted_tokens": 0,
            "available_tokens": 128_000,
            "counted_via": "estimate",
            "warning": "No LLM generation observations found in this trace. Make sure the agent is instrumented with the Langfuse callback.",
            "streaming": False,
        }

    last_gen = generations[-1]
    model = last_gen.get("model") or "unknown"
    context_window = _resolve_context_window(model)

    usage = last_gen.get("usage") or {}
    exact_prompt_tokens = (
        usage.get("promptTokens")
        or usage.get("prompt_tokens")
        or 0
    )

    messages = _extract_messages(last_gen)
    segments, total, counted_via = _build_segments(messages, exact_prompt_tokens)

    return {
        "tool": "langfuse",
        "trace_id": trace_id,
        "trace_name": trace.get("name") or "unnamed",
        "model": model,
        "context_window_tokens": context_window,
        "segments": segments,
        "total_counted_tokens": total,
        "available_tokens": max(0, context_window - total),
        "counted_via": counted_via,
        "warning": None,
        "streaming": False,
    }
