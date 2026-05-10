"""cv_export.py — Context Visualizer export helper for LangGraph agents.

Drop this file next to any LangGraph agent, then:

    from cv_export import export_state

    result = agent.invoke({...})
    export_state(result["messages"], model="qwen2.5", output="state.json")

Load the written state.json in the Context Visualizer at http://localhost:5173
(Agent Context section → paste the absolute path → Load).
"""

import json
from datetime import datetime
from pathlib import Path

# Known context window sizes (tokens). Keys are bare model names; colon
# variants (e.g. "qwen2.5:7b") are resolved by stripping the tag.
CONTEXT_WINDOWS: dict[str, int] = {
    # Ollama / open-weight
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
    "command-r": 131_072,
    # OpenAI
    "gpt-4o": 128_000,
    "gpt-4o-mini": 128_000,
    "gpt-4-turbo": 128_000,
    "gpt-3.5-turbo": 16_385,
    # Cerebras
    "gpt-oss-120b": 128_000,
    # Anthropic
    "claude-opus-4": 200_000,
    "claude-sonnet-4": 200_000,
    "claude-haiku-4": 200_000,
    "claude-3-5-sonnet": 200_000,
    "claude-3-5-haiku": 200_000,
    "claude-3-opus": 200_000,
}


def serialize_message(msg) -> dict:
    """Convert a LangChain message object to a JSON-safe dict."""
    if isinstance(msg.content, str):
        content = msg.content
    elif isinstance(msg.content, list):
        content = " ".join(
            b.get("text", "") if isinstance(b, dict) else str(b)
            for b in msg.content
        )
    else:
        content = str(msg.content)

    entry: dict = {"role": msg.type, "content": content}

    if hasattr(msg, "tool_calls") and msg.tool_calls:
        entry["tool_calls"] = [
            {"name": tc["name"], "args": tc["args"]}
            for tc in msg.tool_calls
        ]

    if hasattr(msg, "name") and msg.name:
        entry["tool_name"] = msg.name

    return entry


def resolve_context_window(model: str, override: int | None = None) -> int:
    if override:
        return override
    bare = model.split(":")[0].lower()
    return CONTEXT_WINDOWS.get(bare, 128_000)


def stream_and_export(
    agent,
    inputs: dict,
    model: str,
    output: str | Path = "state.json",
    context_window: int | None = None,
    tools: list[str] | None = None,
    extra: dict | None = None,
) -> dict:
    """Run agent with streaming and always write state.json, even on crash.

    Uses agent.stream(stream_mode='values') so the full message list is
    captured after every node — export_state() runs in a finally block.

    Intermediate writes include "streaming": true so the Context Visualizer
    watch endpoint knows the run is still in progress.

    Returns:
        dict with 'messages' key, matching agent.invoke() output shape.
    """
    messages = []
    base_extra = extra or {}
    try:
        for chunk in agent.stream(inputs, stream_mode="values"):
            if "messages" in chunk:
                messages = chunk["messages"]
                export_state(
                    messages,
                    model=model,
                    output=output,
                    context_window=context_window,
                    tools=tools,
                    extra={**base_extra, "streaming": True},
                    quiet=True,
                )
    finally:
        if messages:
            export_state(
                messages,
                model=model,
                output=output,
                context_window=context_window,
                tools=tools,
                extra={**base_extra, "streaming": False},
            )
    return {"messages": messages}


def export_state(
    messages: list,
    model: str,
    output: str | Path = "state.json",
    context_window: int | None = None,
    tools: list[str] | None = None,
    extra: dict | None = None,
    quiet: bool = False,
) -> Path:
    """Write a Context Visualizer–compatible state.json.

    Args:
        messages:        result["messages"] from agent.invoke()
        model:           model name, e.g. "qwen2.5" or "gpt-4o"
        output:          destination file path (default: state.json)
        context_window:  override token limit (auto-detected from model name)
        tools:           list of tool names used by the agent
        extra:           any additional fields to include in the JSON

    Returns:
        Resolved Path of the written file.
    """
    out = Path(output)
    state = {
        "model": model,
        "context_window_tokens": resolve_context_window(model, context_window),
        "timestamp": datetime.now().isoformat(),
        "messages": [serialize_message(m) for m in messages],
    }
    if tools:
        state["tools"] = tools
    if extra:
        state.update(extra)

    out.write_text(json.dumps(state, indent=2))
    if not quiet:
        print(f"Context Visualizer state → {out.resolve()}")
    return out
