"""Tests for the Claude Code history slice (spec 2026-12-03_1653).

Run from the repo root: python -m pytest backend/tests
No API key is needed; token counts fall back to len(text) // 4.
"""
import asyncio
import json
from pathlib import Path

import pytest

from backend import token_counter
from backend.parsers import claude_parser
from backend.parsers.claude_parser import parse_claude_context, project_path_to_hash

PROJECT = "/work/demo"


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(token_counter, "_client", None)
    monkeypatch.setattr(token_counter, "_initialized", True)
    monkeypatch.setattr(claude_parser.Path, "home", classmethod(lambda cls: tmp_path))
    return tmp_path


def write_global_claude_md(home: Path, chars: int) -> int:
    path = home / ".claude" / "CLAUDE.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x" * chars)
    return chars // 4  # estimate path


def write_session(home: Path, lines: list[dict]) -> None:
    d = home / ".claude" / "projects" / project_path_to_hash(PROJECT)
    d.mkdir(parents=True, exist_ok=True)
    (d / "session.jsonl").write_text("\n".join(json.dumps(l) for l in lines) + "\n")


def assistant(usage: dict, **extra) -> dict:
    return {"type": "assistant", "message": {"role": "assistant", "usage": usage}, **extra}


def parse() -> dict:
    return asyncio.run(parse_claude_context(PROJECT))


def history_segment(data: dict):
    return next((s for s in data["segments"] if s["id"] == "conversation_history"), None)


CACHED = {"input_tokens": 2, "cache_creation_input_tokens": 142388, "cache_read_input_tokens": 86669}


def test_cached_tokens_are_counted_and_total_matches_measured(home):
    claude_md = write_global_claude_md(home, 4000)
    write_session(home, [{"type": "user"}, assistant({**CACHED, "output_tokens": 630})])

    data = parse()

    assert data["measured_context_tokens"] == 229_059
    assert data["cache"] == CACHED
    assert data["total_counted_tokens"] == 229_059
    hist = history_segment(data)
    assert hist["token_count"] == 229_059 - 2500 - claude_md
    assert hist["usage"] == CACHED


def test_history_never_negative_and_warns(home):
    write_global_claude_md(home, 40_000)  # 10,000 tokens of file slices
    write_session(home, [assistant({"input_tokens": 5000})])

    data = parse()

    assert history_segment(data) is None
    assert data["measured_context_tokens"] == 5000
    assert "measured context" in data["warning"]


def test_sidechain_and_zero_usage_lines_are_skipped(home):
    write_session(home, [
        assistant({"input_tokens": 10, "cache_read_input_tokens": 9990}),
        assistant({"input_tokens": 1, "cache_read_input_tokens": 50_000}, isSidechain=True),
        assistant({"input_tokens": 0, "output_tokens": 0}),
    ])

    data = parse()

    assert data["measured_context_tokens"] == 10_000
    assert history_segment(data)["token_count"] == 10_000 - 2500


def test_input_tokens_only_still_works(home):
    write_session(home, [{"role": "assistant", "usage": {"input_tokens": 12_000}}])

    data = parse()

    assert data["cache"] == {
        "input_tokens": 12_000,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0,
    }
    assert data["total_counted_tokens"] == 12_000


def test_no_usage_falls_back_to_line_estimate(home):
    write_session(home, [{"type": "user"}, {"type": "user"}, {"type": "summary"}])

    data = parse()

    hist = history_segment(data)
    assert hist["token_count"] == 150
    assert hist["is_estimated"] is True
    assert "usage" not in hist
    assert data["measured_context_tokens"] is None
    assert data["cache"] is None
    assert data["total_counted_tokens"] == 2500 + 150


def test_no_session_has_no_history(home):
    data = parse()

    assert history_segment(data) is None
    assert data["measured_context_tokens"] is None
    assert data["total_counted_tokens"] == 2500
