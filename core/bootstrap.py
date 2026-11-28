"""Single wiring point for the whole assistant (no hidden global state)."""

from __future__ import annotations

from dataclasses import dataclass

from config import Settings
from computer import applications, browser, files, system, terminal
from memory import MemoryManager
from skills import coding, productivity, search

from .assistant import Assistant
from .brain import Brain
from .events import EventBus
from .security import SecurityPolicy
from .tooling import ToolRegistry


@dataclass
class AppContext:
    settings: Settings
    bus: EventBus
    memory: MemoryManager
    brain: Brain
    policy: SecurityPolicy
    registry: ToolRegistry
    assistant: Assistant

    def status(self) -> dict[str, object]:
        brain_status = self.brain.status()
        return {
            "state": self.assistant.state,
            "wake_phrase": self.settings.wake_phrase,
            "model": self.settings.model,
            "ollama_reachable": brain_status.reachable,
            "model_present": brain_status.model_present,
            "ollama_detail": brain_status.detail,
            "tools": len(self.registry.names),
            "paused": self.assistant.paused,
        }

    def close(self) -> None:
        self.memory.db.close()


def create_context(settings: Settings | None = None) -> AppContext:
    settings = settings or Settings.load()
    bus = EventBus()
    memory = MemoryManager(settings.database_path)
    brain = Brain(settings)
    policy = SecurityPolicy(settings.allowed_roots, settings.confirm_destructive)
    registry = ToolRegistry()

    applications.register_tools(registry, close_confirmation=settings.confirm_destructive)
    files.register_tools(registry, policy)
    browser.register_tools(registry)
    system.register_tools(registry)
    terminal.register_tools(registry, policy)
    search.register_tools(registry, memory, policy)
    productivity.register_tools(registry, memory)
    coding.register_tools(registry, policy)

    assistant = Assistant(settings, bus, memory, brain, registry, policy)
    return AppContext(settings, bus, memory, brain, policy, registry, assistant)
