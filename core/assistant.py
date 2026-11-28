"""Orchestration: state, confirmation flow, planning and tool execution."""

from __future__ import annotations

import inspect
import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from config import DEFAULT_RESPONSE, Settings
from .brain import Brain
from .events import EventBus
from .planner import Planner
from .router import IntentRouter
from .security import SecurityPolicy
from .tooling import Tool, ToolRegistry, ToolResult

IDLE = "idle"
LISTENING = "listening"
THINKING = "thinking"
SPEAKING = "speaking"
PAUSED = "paused"
SHUTDOWN = "shutdown"
CONFIRM_TIMEOUT = 60.0


@dataclass
class PendingConfirmation:
    tool: str
    args: dict[str, Any]
    message: str
    risk: str = "medium"
    created: float = field(default_factory=time.monotonic)

    @property
    def expired(self) -> bool:
        return time.monotonic() - self.created > CONFIRM_TIMEOUT


class Assistant:
    def __init__(self, settings: Settings, bus: EventBus, memory, brain: Brain,
                 registry: ToolRegistry, policy: SecurityPolicy) -> None:
        self.settings = settings
        self.bus = bus
        self.memory = memory
        self.brain = brain
        self.registry = registry
        self.policy = policy
        self.router = IntentRouter(settings, brain, memory, registry)
        self.planner = Planner(self.router)
        self.state = IDLE
        self.paused = False
        self.active_until = 0.0
        self.pending: PendingConfirmation | None = None
        self.last_response = ""
        self._register_internal_tools()

    # ----------------------------------------------------------------- state
    def set_state(self, state: str, **details: Any) -> None:
        self.state = state
        self.bus.publish("state", state=state, **details)

    def wake(self, transcript: str = "") -> None:
        self.paused = False
        self.active_until = time.monotonic() + self.settings.conversation_timeout
        self.set_state(LISTENING, source=transcript)
        self.bus.publish("wake", transcript=transcript)

    @property
    def active(self) -> bool:
        return not self.paused and time.monotonic() < self.active_until

    def extend_active(self) -> None:
        self.active_until = time.monotonic() + self.settings.conversation_timeout

    def pause(self) -> str:
        self.paused = True
        self.pending = None
        self.active_until = 0.0
        self.set_state(PAUSED)
        return "Listening paused. Say 'resume listening' when you need me again, sir."

    def resume(self) -> str:
        self.paused = False
        self.active_until = time.monotonic() + self.settings.conversation_timeout
        self.set_state(LISTENING)
        return "I'm listening, sir."

    # ----------------------------------------------------------- tool wiring
    def _register_internal_tools(self) -> None:
        def remember_fact(text: str) -> ToolResult:
            self.memory.remember(text, category="user_fact")
            return ToolResult.ok(f"I'll remember that: {text}")

        def forget_memory(search: str) -> ToolResult:
            count = self.memory.forget(search=search)
            return ToolResult.ok(f"Forgot {count} matching memory item(s).", {"count": count})

        def inspect_memory() -> ToolResult:
            data = self.memory.inspect()
            facts = [item["content"] for item in data["memories"][:10]]
            return ToolResult.ok(f"I have {len(facts)} memory item(s).", {"memories": facts})

        def get_help() -> ToolResult:
            return ToolResult.ok("Available actions: " + ", ".join(self.registry.names))

        self.registry.register(Tool("pause_listening", "Pause microphone and wake-word monitoring.",
                                    lambda: ToolResult.ok(self.pause())))
        self.registry.register(Tool("resume_listening", "Resume listening after a pause.",
                                    lambda: ToolResult.ok(self.resume())))
        self.registry.register(Tool("confirm_action", "Confirm the pending action.",
                                    lambda: ToolResult.ok("Confirmed.")))
        self.registry.register(Tool("cancel_action", "Cancel the pending action.",
                                    self._cancel_pending))
        self.registry.register(Tool("restart_assistant", "Restart the assistant process.",
                                    self._restart))
        self.registry.register(Tool("shutdown_assistant", "Shut down the assistant process.",
                                    self._shutdown))
        self.registry.register(Tool("remember_fact", "Store a user fact in persistent memory.",
                                    remember_fact, {"text": {"type": "string", "description": "Fact"}}))
        self.registry.register(Tool("forget_memory", "Delete selected memory entries.",
                                    forget_memory, {"search": {"type": "string", "description": "Text to match"}},
                                    risk="medium", needs_confirmation=True))
        self.registry.register(Tool("inspect_memory", "Show stored memories and preferences.",
                                    inspect_memory, {}))
        self.registry.register(Tool("get_help", "List available assistant actions.", get_help, {}))

    def _cancel_pending(self) -> ToolResult:
        if self.pending:
            self.pending = None
            return ToolResult.ok("Action cancelled.")
        return ToolResult.ok("There was nothing pending.")

    def _restart(self) -> ToolResult:
        self.set_state(SHUTDOWN, reason="restart")
        self.bus.publish("restart", requested=True)
        return ToolResult.ok("Restarting BIRINCHI.")

    def _shutdown(self) -> ToolResult:
        self.set_state(SHUTDOWN, reason="shutdown")
        self.bus.publish("shutdown", requested=True)
        return ToolResult.ok("Shutting down BIRINCHI. Goodbye, sir.")

    # ------------------------------------------------------------ confirming
    def _confirmation_prompt(self, tool: str, args: dict[str, Any]) -> str:
        descriptions = {
            "close_application": f"Close {args.get('name', 'that application')}",
            "trash_file": f"Move {args.get('path', 'that file')} to Trash",
            "move_file": f"Move {args.get('source')} to {args.get('destination')}",
            "rename_file": f"Rename {args.get('path')} to {args.get('new_name')}",
            "organize_folder": f"Organize files in {args.get('path')}",
            "restart_system": "Restart the computer",
            "shutdown_system": "Shut down the computer",
            "run_command": f"Run the command: {args.get('command')}",
            "forget_memory": f"Forget memories matching {args.get('search')}",
        }
        action = descriptions.get(tool, f"Run {tool} with {json.dumps(args, ensure_ascii=False)}")
        return f"{action}. Should I proceed? Say yes or no, sir."

    def _request_confirmation(self, tool: str, args: dict[str, Any],
                              message: str = "", risk: str = "medium") -> str:
        clean = {key: value for key, value in args.items() if key != "confirmed"}
        self.pending = PendingConfirmation(
            tool=tool, args=clean, message=message or self._confirmation_prompt(tool, clean), risk=risk
        )
        self.bus.publish("confirmation", required=True, message=self.pending.message, tool=tool)
        return self.pending.message

    def _handle_confirmation(self, text: str) -> str | None:
        pending = self.pending
        if not pending:
            return None
        if pending.expired:
            self.pending = None
            return "That confirmation expired. Please repeat your request."
        lowered = text.lower()
        if any(word in lowered for word in ("yes", "yeah", "ok", "confirm", "do it", "ha ", "xa ", "да", "tasdiqlayman")):
            self.pending = None
            self.bus.publish("confirmation", required=False, tool=pending.tool)
            return self._execute(pending.tool, pending.args, confirmed=True)
        if any(word in lowered for word in ("no", "cancel", "abort", "yo'q", "bekor", "нет", "отмена")):
            self.pending = None
            self.bus.publish("confirmation", required=False, tool=pending.tool)
            return "Understood, I won't do that."
        return "Please say yes or no to confirm."

    # -------------------------------------------------------------- execution
    def _execute(self, tool_name: str, args: dict[str, Any], confirmed: bool = False) -> str:
        tool = self.registry.get(tool_name)
        if tool is None:
            return f"I don't know how to do that ({tool_name})."
        clean = dict(args)
        clean.pop("confirmed", None)
        if confirmed and "confirmed" in inspect.signature(tool.handler).parameters:
            clean["confirmed"] = True
        self.bus.publish("tool", tool=tool_name, args=clean)
        result = self.registry.execute(tool_name, clean)
        self.memory.record_command(tool_name)
        self.memory.audit(tool_name, "ok" if result.success else "failed", tool.risk,
                          json.dumps(clean, ensure_ascii=False, default=str))
        if result.confirm and not confirmed:
            return self._request_confirmation(tool_name, clean, result.message, tool.risk)
        response = self._format_result(result)
        self.bus.publish("tool_result", tool=tool_name, success=result.success, message=response)
        return response

    @staticmethod
    def _format_result(result: ToolResult) -> str:
        if not result.success:
            return result.message
        data = result.data
        if not data:
            return result.message
        if isinstance(data, dict):
            if "files" in data:
                files = data["files"][:5]
                return f"{result.message} " + "; ".join(str(item) for item in files)
            if "output" in data:
                return f"{result.message}\n{str(data['output'])[:1200]}"
            if "memories" in data:
                return f"{result.message} " + "; ".join(str(item) for item in data["memories"][:5])
            if "applications" in data:
                rows = data["applications"][:8]
                return result.message + " " + ", ".join(
                    f"{row['name']}{' (running)' if row.get('running') else ''}" for row in rows)
            parts = [f"{key}: {value}" for key, value in data.items()
                     if key not in {"battery_percent", "charging"}]
            if "battery_percent" in data and data["battery_percent"] is not None:
                parts.append(f"battery: {data['battery_percent']}%")
            return f"{result.message} " + ", ".join(parts[:10])
        return f"{result.message} {data}"

    # --------------------------------------------------------------- dialogue
    def handle_text(self, text: str, source: str = "text") -> str:
        text = str(text).strip()
        if not text:
            return DEFAULT_RESPONSE
        self.bus.publish("transcript", text=text, source=source)
        if source == "voice":
            self.extend_active()
        if self.state != SHUTDOWN:
            self.set_state(THINKING)

        if self.paused:
            decision = self.router.classify(text)
            if decision.tool != "resume_listening":
                return "I'm paused. Say 'resume listening' to wake me, sir."

        confirmation_response = self._handle_confirmation(text)
        if confirmation_response is not None:
            return self._finish(confirmation_response, text)

        plan = self.planner.plan(text)
        responses: list[str] = []
        for step in plan.steps:
            if step.tool == "conversation":
                user_text = step.args.get("text", text)
                language = self.router.language(user_text)
                answer = self.brain.respond(
                    user_text, self.memory.recent_messages(self.settings.context_messages), language
                )
                responses.append(answer)
                continue
            tool = self.registry.get(step.tool)
            args = dict(step.args)
            args.pop("confirmed", None)  # LLM can never bypass confirmation this way
            if tool and tool.needs_confirmation and self.settings.confirm_destructive:
                responses.append(self._request_confirmation(step.tool, args))
                break
            responses.append(self._execute(step.tool, args))
            if step.tool in {"pause_listening", "restart_assistant", "shutdown_assistant"}:
                break
        return self._finish(" ".join(responses).strip() or DEFAULT_RESPONSE, text)

    def _finish(self, response: str, user_text: str) -> str:
        self.last_response = response
        language = self.router.language(user_text)
        self.memory.append_message("user", user_text, language)
        self.memory.append_message("assistant", response, language)
        if self.state not in {SHUTDOWN, PAUSED}:
            self.set_state(IDLE)
        self.bus.publish("response", text=response, language=language)
        return response
