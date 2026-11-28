"""Local knowledge search skills."""

from __future__ import annotations

from pathlib import Path

from core.security import SecurityPolicy
from core.tooling import ToolResult
from memory import MemoryManager


def lookup_fact(query: str, memory: MemoryManager) -> ToolResult:
    rows = memory.memories(search=query, limit=10)
    if not rows:
        return ToolResult.ok("No matching memory found.", {"memories": []})
    return ToolResult.ok(f"Found {len(rows)} memory item(s).",
                         {"memories": [row["content"] for row in rows]})


def search_notes(query: str, folder: str = "~/Documents/Birinchi/notes",
                 policy: SecurityPolicy | None = None) -> ToolResult:
    policy = policy or SecurityPolicy()
    if policy.is_sensitive(folder) or not policy.in_sandbox(folder):
        return ToolResult.fail("Notes folder is outside the allowed roots")
    root = Path(folder).expanduser().resolve()
    if not root.is_dir():
        return ToolResult.ok("No notes folder exists yet.", {"files": []})
    matches = []
    needle = query.lower()
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".md", ".txt"}:
            continue
        if policy.is_sensitive(path) or not policy.in_sandbox(path):
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if needle in path.name.lower() or needle in content.lower():
            matches.append({"path": str(path), "excerpt": content[:300]})
        if len(matches) >= 10:
            break
    return ToolResult.ok(f"Found {len(matches)} note(s).", {"notes": matches})


def register_tools(registry, memory: MemoryManager, policy: SecurityPolicy | None = None) -> None:
    policy = policy or SecurityPolicy()
    from core.tooling import Tool
    registry.register(Tool(
        "lookup_fact", "Search persistent user memories for a topic.",
        lambda query: lookup_fact(query, memory),
        {"query": {"type": "string", "description": "Topic to look up"}},
    ))
    registry.register(Tool(
        "search_notes", "Search local markdown and text notes.",
        lambda query, folder="~/Documents/Birinchi/notes": search_notes(query, folder, policy),
        {"query": {"type": "string", "description": "Text to find"},
         "folder": {"type": "string", "description": "Notes folder", "default": "~/Documents/Birinchi/notes"}},
    ))
