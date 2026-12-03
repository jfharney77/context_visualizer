import glob
import json
import logging
import os
import re
from pathlib import Path

from ..token_counter import count_many

logger = logging.getLogger(__name__)

CONTEXT_WINDOW = 200_000

SKILL_COLORS = [
    "#f4845f", "#e8c547", "#6abf69", "#7b4f9e",
    "#2e86ab", "#a23b72", "#f18f01", "#44bba4",
]


def project_path_to_hash(project_path: str) -> str:
    return project_path.replace("/", "-")


async def parse_claude_context(project_path: str) -> dict:
    segments: list[dict] = []
    warnings: list[str] = []
    home = str(Path.home())

    # 1. System prompt — fixed estimate
    segments.append({
        "id": "system_prompt",
        "label": "System prompt",
        "category": "system",
        "token_count": 2500,
        "char_count": 0,
        "file_path": None,
        "color": "#9e9e9e",
        "is_estimated": True,
    })

    # 2. Global CLAUDE.md
    global_claude_md = os.path.join(home, ".claude", "CLAUDE.md")
    skill_names: list[str] = []
    if os.path.exists(global_claude_md):
        content, ok = _safe_read(os.path.realpath(global_claude_md), warnings)
        if ok:
            skill_names = _extract_skill_names(content)
            segments.append({
                "id": "global_claude_md",
                "label": "CLAUDE.md (global)",
                "category": "config",
                "_content": content,
                "char_count": len(content),
                "file_path": global_claude_md,
                "color": "#4f86c6",
                "is_estimated": False,
            })

    # 3. Global skills (referenced in global CLAUDE.md)
    skill_dir = os.path.join(home, ".claude", "skills")
    for i, skill_name in enumerate(skill_names):
        skill_path = os.path.join(skill_dir, skill_name, "SKILL.md")
        if not os.path.exists(skill_path):
            continue
        real = os.path.realpath(skill_path)
        if not os.path.exists(real):
            logger.warning("Broken symlink: %s", skill_path)
            continue
        content, ok = _safe_read(real, warnings)
        if ok:
            segments.append({
                "id": f"skill_global_{skill_name}",
                "label": f"Skill: {skill_name}",
                "category": "skill",
                "_content": content,
                "char_count": len(content),
                "file_path": skill_path,
                "color": SKILL_COLORS[i % len(SKILL_COLORS)],
                "is_estimated": False,
            })

    # 4. Local CLAUDE.md
    local_claude_md = os.path.join(project_path, ".claude", "CLAUDE.md")
    if os.path.exists(local_claude_md):
        real = os.path.realpath(local_claude_md)
        content, ok = _safe_read(real, warnings)
        if ok:
            segments.append({
                "id": "local_claude_md",
                "label": "CLAUDE.md (local)",
                "category": "config",
                "_content": content,
                "char_count": len(content),
                "file_path": local_claude_md,
                "color": "#2e86ab",
                "is_estimated": False,
            })

    # 5. Local skills
    local_skills_pat = os.path.join(project_path, ".claude", "skills", "*", "SKILL.md")
    for skill_path in sorted(glob.glob(local_skills_pat)):
        real = os.path.realpath(skill_path)
        if not os.path.exists(real):
            logger.warning("Broken symlink: %s", skill_path)
            continue
        skill_name = os.path.basename(os.path.dirname(skill_path))
        content, ok = _safe_read(real, warnings)
        if ok:
            segments.append({
                "id": f"skill_local_{skill_name}",
                "label": f"Skill (local): {skill_name}",
                "category": "skill",
                "_content": content,
                "char_count": len(content),
                "file_path": skill_path,
                "color": "#a23b72",
                "is_estimated": False,
            })

    # 6. Local rules
    local_rules_pat = os.path.join(project_path, ".claude", "rules", "*.md")
    for rule_path in sorted(glob.glob(local_rules_pat)):
        real = os.path.realpath(rule_path)
        if not os.path.exists(real):
            logger.warning("Broken symlink: %s", rule_path)
            continue
        rule_name = os.path.splitext(os.path.basename(rule_path))[0]
        content, ok = _safe_read(real, warnings)
        if ok:
            segments.append({
                "id": f"rule_{rule_name}",
                "label": f"Rule: {rule_name}",
                "category": "rule",
                "_content": content,
                "char_count": len(content),
                "file_path": rule_path,
                "color": "#f18f01",
                "is_estimated": False,
            })

    # 7. Memory files
    project_hash = project_path_to_hash(project_path)
    memory_dir = os.path.join(home, ".claude", "projects", project_hash, "memory")
    if os.path.isdir(memory_dir):
        for mem_path in sorted(glob.glob(os.path.join(memory_dir, "*.md"))):
            mem_name = os.path.splitext(os.path.basename(mem_path))[0]
            content, ok = _safe_read(mem_path, warnings)
            if ok:
                segments.append({
                    "id": f"memory_{mem_name}",
                    "label": f"Memory: {mem_name}",
                    "category": "memory",
                    "_content": content,
                    "char_count": len(content),
                    "file_path": mem_path,
                    "color": "#c73e1d",
                    "is_estimated": False,
                })

    # 8. Conversation history (computed after the file slices are counted)
    project_claude_dir = os.path.join(home, ".claude", "projects", project_hash)
    history = _read_conversation_history(project_claude_dir)

    # Count tokens for all content-bearing segments concurrently
    content_segs = [s for s in segments if "_content" in s]
    counted_via = "estimate"
    if content_segs:
        results = await count_many([s["_content"] for s in content_segs])
        methods: set[str] = set()
        for seg, (count, method) in zip(content_segs, results):
            seg["token_count"] = count
            seg["is_estimated"] = method == "estimate"
            methods.add(method)
        counted_via = "estimate" if "estimate" in methods else "anthropic_api"

    for s in segments:
        s.pop("_content", None)

    measured_context = None
    cache = None
    if history["usage"] is not None:
        # The last turn's prompt already contains every file slice above, so
        # history is what's left of it; adding the full figure would count
        # those files twice.
        cache = history["usage"]
        measured_context = sum(cache.values())
        others = sum(s["token_count"] for s in segments)
        history_tokens = max(0, measured_context - others)
        if measured_context < others:
            warnings.append(
                f"The files counted here ({others:,} tokens) add up to more than the "
                f"last turn's measured context ({measured_context:,} tokens), so they "
                "were probably edited after that turn; conversation history is shown as 0."
            )
        if history_tokens > 0:
            segments.append({
                "id": "conversation_history",
                "label": "Conversation history",
                "category": "history",
                "token_count": history_tokens,
                "char_count": 0,
                "file_path": None,
                "color": "#5c4033",
                "is_estimated": any(s["is_estimated"] for s in segments),
                "usage": cache,
            })
    elif history["tokens"] > 0:
        segments.append({
            "id": "conversation_history",
            "label": "Conversation history",
            "category": "history",
            "token_count": history["tokens"],
            "char_count": 0,
            "file_path": None,
            "color": "#5c4033",
            "is_estimated": True,
        })

    total = sum(s["token_count"] for s in segments)
    return {
        "tool": "claude",
        "project_path": project_path,
        "context_window_tokens": CONTEXT_WINDOW,
        "segments": segments,
        "total_counted_tokens": total,
        "available_tokens": max(0, CONTEXT_WINDOW - total),
        "counted_via": counted_via,
        "measured_context_tokens": measured_context,
        "cache": cache,
        "warning": "; ".join(warnings) if warnings else None,
    }


def _safe_read(path: str, warnings: list[str]) -> tuple[str, bool]:
    try:
        return Path(path).read_text(encoding="utf-8"), True
    except Exception as e:
        warnings.append(f"Could not read {path}: {e}")
        return "", False


def _extract_skill_names(claude_md: str) -> list[str]:
    return re.findall(r'`~/.claude/skills/([^/`]+)/SKILL\.md`', claude_md)


USAGE_FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def _prompt_usage(obj: dict) -> dict | None:
    """Prompt-side usage of one assistant line, or None if it has none.

    Claude Code caches most of each prompt, so the prompt size is the sum of
    uncached, cache-written and cache-read input tokens.
    """
    usage = obj.get("usage") or (obj.get("message") or {}).get("usage")
    if not isinstance(usage, dict):
        return None
    fields = {k: int(usage.get(k) or 0) for k in USAGE_FIELDS}
    return fields if sum(fields.values()) > 0 else None


def _read_conversation_history(project_claude_dir: str) -> dict:
    """Read the last main-thread turn's prompt usage from the newest session.

    Returns {"usage": {...} or None, "tokens": int}. When usage is found,
    "tokens" is the measured prompt size; otherwise it is a rough lines x 50
    estimate of the history alone (0 when there is no session).
    """
    empty = {"usage": None, "tokens": 0}
    if not os.path.isdir(project_claude_dir):
        return empty

    jsonl_files = glob.glob(os.path.join(project_claude_dir, "*.jsonl"))
    if not jsonl_files:
        return empty

    latest = max(jsonl_files, key=os.path.getmtime)
    try:
        with open(latest, "rb") as f:
            try:
                f.seek(-8192, 2)
            except OSError:
                f.seek(0)
            tail = f.read().decode("utf-8", errors="replace")

        for line in reversed(tail.strip().split("\n")):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            # Handle both {"type":"assistant",...} and {"role":"assistant",...} formats
            role = obj.get("type") or obj.get("role")
            if role != "assistant" or obj.get("isSidechain"):
                continue  # subagent turns have their own, separate context
            usage = _prompt_usage(obj)
            if usage:
                return {"usage": usage, "tokens": sum(usage.values())}

        lines = [l for l in tail.strip().split("\n") if l.strip()]
        return {"usage": None, "tokens": len(lines) * 50}
    except Exception as e:
        logger.warning("Could not read conversation history from %s: %s", latest, e)
        return empty
