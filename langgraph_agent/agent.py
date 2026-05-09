#!/usr/bin/env python3
"""ReAct weather agent — LangGraph + Ollama.

Usage:
    python agent.py "What's the weather in Tokyo?"
    python agent.py          # prompts interactively

After each run, state.json is written next to this file.
Load it in the Context Visualizer to see the full message breakdown.
"""

import os
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=DeprecationWarning, module="langgraph")
warnings.filterwarnings("ignore", message=".*create_react_agent.*")
warnings.filterwarnings("ignore", message=".*allowed_objects.*")

from dotenv import load_dotenv
from langchain_ollama import ChatOllama
from langgraph.prebuilt import create_react_agent

from cv_export import export_state
from tools import get_weather

load_dotenv(Path(__file__).parent / ".env")

MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

SYSTEM_PROMPT = (
    "You are a helpful assistant. Use the get_weather tool to look up current "
    "weather conditions when asked. Always use the tool — do not guess."
)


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

    for msg in messages:
        role = getattr(msg, "type", "?").upper()
        content = msg.content if isinstance(msg.content, str) else ""
        if content:
            print(f"[{role}] {content}")
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            for tc in msg.tool_calls:
                print(f"[AI→TOOL] {tc['name']}({tc['args']})")

    export_state(
        messages,
        model=MODEL,
        output=Path(__file__).parent / "state.json",
        tools=[get_weather.name],
        extra={"query": query},
    )


if __name__ == "__main__":
    main()
