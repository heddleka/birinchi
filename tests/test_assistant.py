import pytest

from config import Settings
from core.assistant import IDLE, PAUSED, SHUTDOWN
from core.bootstrap import create_context
from core.tooling import ToolResult


class FakeBrain:
    def respond(self, text, context=None, language=""):
        return "Mock answer"

    def choose_tool(self, text, schemas):
        return None

    def status(self):
        from core.brain import BrainStatus
        return BrainStatus(False, False, "fake", "offline")


@pytest.fixture
def ctx(tmp_path):
    settings = Settings(data_path=str(tmp_path), confirm_destructive=True)
    context = create_context(settings)
    context.brain = FakeBrain()
    context.assistant.brain = FakeBrain()
    context.assistant.router.brain = None
    return context


def test_conversation_uses_brain_and_stores_history(ctx):
    response = ctx.assistant.handle_text("tell me something interesting")
    assert response == "Mock answer"
    rows = ctx.memory.recent_messages(2)
    assert [row["role"] for row in rows] == ["user", "assistant"]


def test_tool_execution_and_audit(ctx):
    calls = []
    ctx.registry._tools["set_volume"].handler = lambda level: (
        calls.append(level) or ToolResult.ok(f"Volume {level}%", {"volume": int(level)}))
    response = ctx.assistant.handle_text("set volume to 40")
    assert calls == ["40"]
    assert "40" in response
    assert ctx.memory.audit_log()[0]["action"] == "set_volume"


def test_confirmation_required_then_approved(ctx):
    calls = []
    ctx.registry._tools["close_application"].handler = lambda name: (
        calls.append(name) or ToolResult.ok(f"Closed {name}"))
    first = ctx.assistant.handle_text("close firefox")
    assert "Should I proceed" in first and not calls
    second = ctx.assistant.handle_text("yes")
    assert calls == ["firefox"] and "Closed" in second


def test_confirmation_declined(ctx):
    calls = []
    ctx.registry._tools["close_application"].handler = lambda name: (
        calls.append(name) or ToolResult.ok("closed"))
    ctx.assistant.handle_text("close firefox")
    assert "won't do that" in ctx.assistant.handle_text("no")
    assert calls == []


def test_llm_cannot_bypass_confirmation(ctx):
    calls = []
    ctx.registry._tools["close_application"].handler = lambda name: (
        calls.append(name) or ToolResult.ok("closed"))
    response = ctx.assistant.handle_text("close firefox", source="voice")
    assert "Should I proceed" in response
    assert not calls


def test_pause_and_resume(ctx):
    assert "paused" in ctx.assistant.handle_text("stop listening")
    assert ctx.assistant.state == PAUSED
    assert "paused" in ctx.assistant.handle_text("open firefox").lower()
    assert "listening" in ctx.assistant.handle_text("resume listening").lower()
    assert ctx.assistant.paused is False


def test_shutdown_event(ctx):
    events = []
    ctx.bus.subscribe("shutdown", lambda event: events.append(event))
    ctx.assistant.handle_text("shut down birinchi")
    assert events and ctx.assistant.state == SHUTDOWN


def test_internal_memory_tools(ctx):
    ctx.assistant.handle_text("remember that I prefer tea")
    assert ctx.memory.memories(search="tea")
    assert "tea" in ctx.assistant.handle_text("show my memories")
