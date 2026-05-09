import glob
import json
import logging
import os
from pathlib import Path

from ..token_counter import count_many

logger = logging.getLogger(__name__)

CONTEXT_WINDOW = 200_000


async def parse_windsurf_context(project_path: str) -> dict:
    segments: list[dict] = []
    warnings: list[str] = []
    home = str(Path.home())

    # 1. System prompt — fixed estimate
    segments.append({
        "id": "system_prompt",
        "label": "System prompt",
        "category": "system",
        "token_count": 2000,
        "char_count": 0,
        "file_path": None,
        "color": "#9e9e9e",
        "is_estimated": True,
    })

    # 2. Global rules (included even if 0 bytes)
    global_rules = os.path.join(home, ".codeium", "windsurf", "memories", "global_rules.md")
    try:
        content = Path(global_rules).read_text(encoding="utf-8") if os.path.exists(global_rules) else ""
        segments.append({
            "id": "global_rules",
            "label": "Global rules",
            "category": "config",
            "_content": content,
            "char_count": len(content),
            "file_path": global_rules,
            "color": "#4f86c6",
            "is_estimated": False,
        })
    except Exception as e:
        warnings.append(f"Could not read global rules: {e}")

    # 3. MCP config
    mcp_path = os.path.join(home, ".codeium", "windsurf", "mcp_config.json")
    if os.path.exists(mcp_path):
        try:
            content = Path(mcp_path).read_text(encoding="utf-8")
            try:
                n = len(json.loads(content).get("mcpServers", {}))
                label = f"MCP config ({n} server{'s' if n != 1 else ''})"
            except json.JSONDecodeError:
                label = "MCP config"
            segments.append({
                "id": "mcp_config",
                "label": label,
                "category": "config",
                "_content": content,
                "char_count": len(content),
                "file_path": mcp_path,
                "color": "#7b4f9e",
                "is_estimated": False,
            })
        except Exception as e:
            warnings.append(f"Could not read MCP config: {e}")

    # 4. Project rules
    for rule_path in sorted(glob.glob(os.path.join(project_path, ".windsurf", "rules", "*.md"))):
        rule_name = os.path.splitext(os.path.basename(rule_path))[0]
        try:
            content = Path(rule_path).read_text(encoding="utf-8")
            segments.append({
                "id": f"rule_{rule_name}",
                "label": f"Rule: {rule_name}",
                "category": "rule",
                "_content": content,
                "char_count": len(content),
                "file_path": rule_path,
                "color": "#2e86ab",
                "is_estimated": False,
            })
        except Exception as e:
            warnings.append(f"Could not read rule {rule_path}: {e}")

    # 5. Project skills
    for skill_path in sorted(glob.glob(os.path.join(project_path, ".windsurf", "skills", "*", "SKILL.md"))):
        skill_name = os.path.basename(os.path.dirname(skill_path))
        try:
            content = Path(skill_path).read_text(encoding="utf-8")
            segments.append({
                "id": f"skill_{skill_name}",
                "label": f"Skill: {skill_name}",
                "category": "skill",
                "_content": content,
                "char_count": len(content),
                "file_path": skill_path,
                "color": "#a23b72",
                "is_estimated": False,
            })
        except Exception as e:
            warnings.append(f"Could not read skill {skill_path}: {e}")

    # Binary cascade files — always warn
    cascade_dir = os.path.join(home, ".codeium", "windsurf", "cascade")
    if os.path.isdir(cascade_dir) and glob.glob(os.path.join(cascade_dir, "*.pb")):
        warnings.append(
            "Windsurf conversation history cannot be parsed (binary protobuf format)"
        )

    # Count tokens concurrently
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

    total = sum(s["token_count"] for s in segments)
    return {
        "tool": "windsurf",
        "project_path": project_path,
        "context_window_tokens": CONTEXT_WINDOW,
        "segments": segments,
        "total_counted_tokens": total,
        "available_tokens": max(0, CONTEXT_WINDOW - total),
        "counted_via": counted_via,
        "warning": "; ".join(warnings) if warnings else None,
    }
