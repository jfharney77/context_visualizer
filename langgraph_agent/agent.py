#!/usr/bin/env python3
"""ReAct weather agent — LangGraph + Ollama.

Usage:
    python agent.py "What's the weather in Tokyo?"
    python agent.py          # prompts interactively

After each run, state.json is written next to this file.
Load it in the Context Visualizer to see the full message breakdown.
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import warnings

warnings.filterwarnings("ignore", category=DeprecationWarning, module="langgraph")
warnings.filterwarnings("ignore", message=".*create_react_agent.*")
warnings.filterwarnings("ignore", message=".*allowed_objects.*")

from dotenv import load_dotenv
from langchain_ollama import ChatOllama

try:
    from langchain.agents import create_react_agent as _cra  # noqa: F401
    # LangGraph 1.0 moved it; use the new prebuilt shim
    from langgraph.prebuilt import create_react_agent
except ImportError:
    from langgraph.prebuilt import create_react_agent

from tools import get_weather

load_dotenv(Path(__file__).parent / ".env")

MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

CONTEXT_WINDOWS = {
    "llama3.2": 131_072,
    "llama3.1": 131_072,
    "llama3": 8_192,
    "mistral": 32_768,
    "mistral-nemo": 131_072,
    "qwen2.5": 32_768,
    "phi3": 131_072,
    "phi3.5": 131_072,
    "gemma2": 8_192,
}

SYSTEM_PROMPT = (
    "You are a helpful assistant. Use the get_weather tool to look up current "
    "weather conditions when asked. Always use the tool — do not guess."
)

STATE_FILE = Path(__file__).parent / "state.json"


def serialize_message(msg) -> dict:
    content = msg.content if isinstance(msg.content, str) else str(msg.content)
    entry = {"role": msg.type, "content": content}
    if hasattr(msg, "tool_calls") and msg.tool_calls:
        entry["tool_calls"] = [
            {"name": tc["name"], "args": tc["args"]} for tc in msg.tool_calls
        ]
    if hasattr(msg, "name") and msg.name:
        entry["tool_name"] = msg.name
    return entry


def main():
    query = " ".join(sys.argv[1:]).strip() if len(sys.argv) > 1 else ""
    if not query:
        query = input("Query: ").strip() or "What's the weather in New York?"

    print(f"\nModel : {MODEL}")
    print(f"Query : {query}\n")

    llm = ChatOllama(model=MODEL, base_url=OLLAMA_BASE_URL)
    agent = create_react_agent(llm, [get_weather])

    result = agent.invoke({
        "messages": [
            ("system", SYSTEM_PROMPT),
            ("user", query),
        ]
    })

    messages = result["messages"]

    # Print conversation
    for msg in messages:
        role = getattr(msg, "type", "?").upper()
        content = msg.content if isinstance(msg.content, str) else ""
        if content:
            print(f"[{role}] {content}")
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            for tc in msg.tool_calls:
                print(f"[AI→TOOL] {tc['name']}({tc['args']})")

    # Export state for context visualizer
    state = {
        "model": MODEL,
        "context_window_tokens": CONTEXT_WINDOWS.get(MODEL, 128_000),
        "timestamp": datetime.now().isoformat(),
        "query": query,
        "messages": [serialize_message(m) for m in messages],
        "tools": [get_weather.name],
    }
    STATE_FILE.write_text(json.dumps(state, indent=2))
    print(f"\nState exported → {STATE_FILE}")


if __name__ == "__main__":
    main()
