import subprocess

import pytest

from core.security import SecurityPolicy
from core.tooling import ToolRegistry
from memory import MemoryManager
from skills import coding, productivity, search


def test_lookup_fact(tmp_path):
    memory = MemoryManager(tmp_path / "memory.sqlite3")
    memory.remember("User likes green tea", "preference")
    result = search.lookup_fact("tea", memory)
    assert result.success and "green tea" in str(result.data)


def test_notes_are_written_locally(tmp_path, monkeypatch):
    monkeypatch.setattr(productivity, "NOTES_FOLDER", tmp_path / "notes")
    result = productivity.add_note("Remember the meeting", "Meeting")
    assert result.success and (tmp_path / "notes").iterdir()
    result = search.search_notes("meeting", str(tmp_path / "notes"), SecurityPolicy([tmp_path]))
    assert "Remember the meeting" in result.data["notes"][0]["excerpt"]
    assert not search.search_notes("meeting", "/etc", SecurityPolicy([tmp_path])).success


def test_todo_lifecycle(tmp_path):
    memory = MemoryManager(tmp_path / "memory.sqlite3")
    productivity.add_todo("Buy milk", memory)
    assert "Buy milk" in productivity.list_todos(memory).data["tasks"]
    assert productivity.complete_todo("milk", memory).data["count"] == 1
    assert not productivity.list_todos(memory).data["tasks"]


def test_git_status_read_only(tmp_path):
    folder = tmp_path / "project"
    folder.mkdir()
    subprocess.run(["git", "init", "-q", str(folder)], check=False)
    policy = SecurityPolicy([tmp_path])
    result = coding.git_status(str(folder), policy)
    assert result.success
    assert not coding.git_status("/etc", policy).success


def test_find_python_files(tmp_path):
    (tmp_path / "module.py").write_text("x = 1\n", encoding="utf-8")
    result = coding.find_python_files(str(tmp_path), SecurityPolicy([tmp_path]))
    assert result.success and any(item.endswith("module.py") for item in result.data["files"])


def test_skills_register_tools(tmp_path):
    registry = ToolRegistry()
    memory = MemoryManager(tmp_path / "memory.sqlite3")
    policy = SecurityPolicy([tmp_path])
    search.register_tools(registry, memory, policy)
    productivity.register_tools(registry, memory)
    coding.register_tools(registry, policy)
    assert {"lookup_fact", "add_note", "add_todo", "git_status"} <= set(registry.names)
