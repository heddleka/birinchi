"""Note-taking and task skills backed by local files and SQLite."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from core.tooling import ToolResult
from memory import MemoryManager

NOTES_FOLDER = Path.home() / "Documents" / "Birinchi" / "notes"


def add_note(text: str, title: str = "") -> ToolResult:
    text = str(text).strip()
    if not text:
        return ToolResult.fail("Note cannot be empty")
    NOTES_FOLDER.mkdir(parents=True, exist_ok=True)
    target = NOTES_FOLDER / f"{date.today().isoformat()}.md"
    heading = f"\n## {title.strip() or 'Note'}\n" if title else "\n## Note\n"
    with target.open("a", encoding="utf-8") as handle:
        handle.write(f"{heading}{text}\n")
    return ToolResult.ok(f"Note saved to {target}.", {"path": str(target)})


def add_todo(text: str, memory: MemoryManager) -> ToolResult:
    text = str(text).strip()
    if not text:
        return ToolResult.fail("Task cannot be empty")
    memory.remember(text, category="todo", tags=["open"])
    return ToolResult.ok(f"Added task: {text}")


def list_todos(memory: MemoryManager) -> ToolResult:
    rows = [row for row in memory.memories(category="todo") if "done" not in row["tags"]]
    return ToolResult.ok(f"{len(rows)} open task(s).",
                         {"tasks": [row["content"] for row in rows]})


def complete_todo(text: str, memory: MemoryManager) -> ToolResult:
    count = memory.forget_category("todo", search=text)
    return ToolResult.ok(f"Completed {count} task(s).", {"count": count})


def register_tools(registry, memory: MemoryManager) -> None:
    from core.tooling import Tool
    registry.register(Tool("add_note", "Append a note to today's local markdown journal.",
                           add_note,
                           {"text": {"type": "string", "description": "Note text"},
                            "title": {"type": "string", "description": "Optional title", "default": ""}}))
    registry.register(Tool("add_todo", "Add a task to persistent memory.",
                           lambda text: add_todo(text, memory),
                           {"text": {"type": "string", "description": "Task description"}}))
    registry.register(Tool("list_todos", "List open tasks.",
                           lambda: list_todos(memory), {}))
    registry.register(Tool("complete_todo", "Remove a completed task from memory.",
                           lambda text: complete_todo(text, memory),
                           {"text": {"type": "string", "description": "Task text"}},
                           risk="medium", needs_confirmation=True))
