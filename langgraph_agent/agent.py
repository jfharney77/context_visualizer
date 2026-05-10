#!/usr/bin/env python3
"""ReAct weather agent — LangGraph + Ollama or Cerebras.

Usage:
    python agent.py "What's the weather in Tokyo?"
    python agent.py          # prompts interactively

Set LLM_PROVIDER=ollama (default) or LLM_PROVIDER=cerebras in .env.
After each run, state.json is written next to this file.
Load it in the Context Visualizer to see the full message breakdown.
"""

import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=DeprecationWarning, module="langgraph")
warnings.filterwarnings("ignore", message=".*create_react_agent.*")
warnings.filterwarnings("ignore", message=".*allowed_objects.*")

from langgraph.prebuilt import create_react_agent

from cv_export import stream_and_export
from llm import MODEL, PROVIDER, build_llm
from tools import get_weather

SYSTEM_PROMPT = (
    "You are a helpful assistant. Use the get_weather tool to look up current "
    "weather conditions when asked. Always use the tool — do not guess."
)


def main():
    query = " ".join(sys.argv[1:]).strip() if len(sys.argv) > 1 else ""
    if not query:
        query = input("Query: ").strip() or "What's the weather in New York?"

    print(f"\nProvider : {PROVIDER}")
    print(f"Model    : {MODEL}")
    print(f"Query    : {query}\n")

    llm = build_llm()
    agent = create_react_agent(llm, [get_weather])

    result = stream_and_export(
        agent,
        {"messages": [("system", SYSTEM_PROMPT), ("user", query)]},
        model=MODEL,
        output=Path(__file__).parent / "state.json",
        tools=[get_weather.name],
        extra={"query": query},
    )

    messages = result["messages"]

    for msg in messages:
        role = getattr(msg, "type", "?").upper()
        content = msg.content if isinstance(msg.content, str) else ""
        if content:
            print(f"[{role}] {content}")
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            for tc in msg.tool_calls:
                print(f"[AI→TOOL] {tc['name']}({tc['args']})")


if __name__ == "__main__":
    main()
