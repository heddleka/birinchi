import pytest

from memory import MemoryManager


@pytest.fixture
def memory(tmp_path):
    return MemoryManager(tmp_path / "memory.sqlite3")


def test_preferences_survive_reopen(tmp_path, memory):
    memory.set_preference("wake_phrase", "ok computer")
    assert memory.get_preference("wake_phrase") == "ok computer"
    reopened = MemoryManager(tmp_path / "memory.sqlite3")
    assert reopened.get_preference("wake_phrase") == "ok computer"
    assert memory.delete_preference("wake_phrase")
    assert memory.get_preference("wake_phrase", "fallback") == "fallback"


def test_credentials_refused(memory):
    with pytest.raises(ValueError):
        memory.set_preference("api_key", "secret-value")


def test_conversation_context_is_chronological(memory):
    memory.append_message("user", "hello", "en")
    memory.append_message("assistant", "hi", "en")
    context = memory.recent_messages(2)
    assert [item["role"] for item in context] == ["user", "assistant"]
    assert memory.clear_conversation() == 2


def test_memories_add_search_forget(memory):
    memory.remember("User prefers tea", "preference", ["drink"])
    rows = memory.memories(search="tea")
    assert len(rows) == 1
    assert memory.forget(memory_id=rows[0]["id"]) == 1
    assert memory.memories(search="tea") == []


def test_shortcuts_and_stats(memory):
    memory.add_shortcut("focus mode", "open app: code")
    assert memory.shortcuts()[0]["phrase"] == "focus mode"
    assert memory.delete_shortcut("focus mode")
    memory.record_command("open_app")
    memory.record_command("open_app")
    assert memory.frequent_commands()[0]["calls"] == 2


def test_audit_redacts_secrets(memory):
    memory.audit("open_app", "ok", "low", "token=supersecret")
    assert "supersecret" not in memory.audit_log()[0]["details"]


def test_inspect_returns_all_sections(memory):
    memory.remember("fact")
    data = memory.inspect()
    assert set(data) >= {"preferences", "memories", "shortcuts", "frequent_commands"}
