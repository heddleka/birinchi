"""Typed tool registry used by the router and the language model."""

from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from typing import Callable


class ToolError(Exception):
    """Raised when a tool cannot complete an authorized operation."""


@dataclass
class ToolResult:
    success: bool
    message: str
    data: object = None
    confirm: bool = False  # set by tools that need a second-step confirmation
    confirmation_token: str = ""

    @classmethod
    def ok(cls, message: str, data: object = None) -> "ToolResult":
        return cls(True, message, data)

    @classmethod
    def fail(cls, message: str) -> "ToolResult":
        return cls(False, message)


@dataclass
class Tool:
    name: str
    description: str
    handler: Callable[..., ToolResult]
    parameters: dict[str, object] = field(default_factory=dict)
    risk: str = "low"
    needs_confirmation: bool = False
    examples: list[str] = field(default_factory=list)

    def schema(self) -> dict[str, object]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }


class ToolRegistry:
    """Registry of explicit, validated operations."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Tool already registered: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    @property
    def names(self) -> list[str]:
        return sorted(self._tools)

    def schemas(self) -> list[dict[str, object]]:
        return [tool.schema() for tool in self._tools.values()]

    def describe(self) -> str:
        lines = []
        for name in self.names:
            tool = self._tools[name]
            lines.append(f"- {name}: {tool.description}")
        return "\n".join(lines)

    def execute(self, name: str, args: dict[str, object] | None = None) -> ToolResult:
        tool = self._tools.get(name)
        if tool is None:
            return ToolResult.fail(f"Unknown tool: {name}")
        args = dict(args or {})
        signature = inspect.signature(tool.handler)
        valid = set(signature.parameters)
        unknown = set(args) - valid
        if unknown:
            return ToolResult.fail(f"Unsupported arguments for {name}: {', '.join(sorted(unknown))}")
        missing = [param.name for param in signature.parameters.values()
                   if param.default is inspect.Parameter.empty and param.name not in args]
        if missing:
            return ToolResult.fail(f"Missing arguments for {name}: {', '.join(missing)}")
        try:
            result = tool.handler(**args)
        except Exception as exc:  # tools report their own errors; this is a safety net
            return ToolResult.fail(f"{name} failed: {type(exc).__name__}: {exc}")
        if not isinstance(result, ToolResult):
            return ToolResult.fail(f"Tool {name} returned an invalid result")
        return result


def string_param(description: str, default: str = "") -> dict[str, object]:
    return {"type": "string", "description": description, "default": default}


def bool_param(description: str, default: bool = False) -> dict[str, object]:
    return {"type": "boolean", "description": description, "default": default}


def int_param(description: str, default: int = 0) -> dict[str, object]:
    return {"type": "integer", "description": description, "default": default}


__all__ = ["Tool", "ToolError", "ToolRegistry", "ToolResult",
           "string_param", "bool_param", "int_param"]
