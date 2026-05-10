"""llm.py — Build the LLM for the current provider (Ollama or Cerebras).

Set LLM_PROVIDER=ollama (default) or LLM_PROVIDER=cerebras in .env.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

PROVIDER = os.getenv("LLM_PROVIDER", "ollama").lower()

# Model name — each provider reads its own env var
if PROVIDER == "cerebras":
    MODEL = os.getenv("CEREBRAS_MODEL", "gpt-oss-120b")
else:
    MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5")

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
CEREBRAS_API_KEY = os.getenv("CEREBRAS_API_KEY", "")
CEREBRAS_BASE_URL = "https://api.cerebras.ai/v1"


def build_llm():
    """Return a LangChain chat model for the configured provider."""
    if PROVIDER == "cerebras":
        from langchain_openai import ChatOpenAI
        if not CEREBRAS_API_KEY:
            raise ValueError("CEREBRAS_API_KEY must be set in langgraph_agent/.env")
        return ChatOpenAI(
            model=MODEL,
            api_key=CEREBRAS_API_KEY,
            base_url=CEREBRAS_BASE_URL,
        )
    else:
        from langchain_ollama import ChatOllama
        return ChatOllama(model=MODEL, base_url=OLLAMA_BASE_URL)
