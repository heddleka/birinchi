"""Validated terminal commands only — never raw model-generated shell strings."""

from __future__ import annotations

import shlex
import shutil
import subprocess
from pathlib import Path

from core.security import SecurityPolicy
from core.tooling import ToolResult

EXPLANATIONS = {
    "pwd": "print the current directory",
    "date": "show the current date and time",
    "whoami": "show the current user name",
    "uname": "show system information",
    "uptime": "show how long the system has been running",
    "df": "show free disk space",
    "free": "show memory usage",
    "ls": "list files",
    "cat": "print the contents of a text file",
    "head": "print the first lines of a text file",
    "tail": "print the last lines of a text file",
    "wc": "count lines, words or characters",
    "du": "estimate folder size",
    "find": "search for files",
    "git": "run a read-only git command",
    "python3": "check the Python version",
}


def _parse_argv(command: str | list[str]) -> tuple[list[str], str]:
    if isinstance(command, (list, tuple)):
        argv = [str(item) for item in command]
    else:
        try:
            argv = shlex.split(str(command))
        except ValueError as exc:
            return [], f"Invalid command syntax: {exc}"
    return argv, ""


def explain_command(command: str | list[str]) -> ToolResult:
    argv, error = _parse_argv(command)
    if error:
        return ToolResult.fail(error)
    decision = SecurityPolicy().validate_command(argv)
    explanation = EXPLANATIONS.get(argv[0] if argv else "", "an unrecognized command")
    summary = f"This will {explanation}" + (f" with arguments: {' '.join(argv[1:])}" if len(argv) > 1 else "")
    if not decision.allowed:
        summary += f". BLOCKED: {decision.reason}"
    return ToolResult.ok(summary, {"allowed": decision.allowed, "argv": argv})


def run_command(command: str | list[str], policy: SecurityPolicy | None = None,
                timeout: int = 15) -> ToolResult:
    argv, error = _parse_argv(command)
    if error:
        return ToolResult.fail(error)
    policy = policy or SecurityPolicy()
    decision = policy.validate_command(argv)
    if not decision.allowed:
        return ToolResult.fail(f"Command refused: {decision.reason}")
    if not shutil.which(argv[0]):
        return ToolResult.fail(f"Command is not installed: {argv[0]}")
    try:
        completed = subprocess.run(argv, capture_output=True, text=True, timeout=max(1, min(timeout, 30)),
                                   cwd=str(Path.home()), check=False)
    except subprocess.TimeoutExpired:
        return ToolResult.fail("Command timed out after 15 seconds")
    except OSError as exc:
        return ToolResult.fail(f"Could not run command: {exc}")
    from core.security import SecurityPolicy as Redactor
    output = Redactor.redact((completed.stdout or "") + (completed.stderr or ""))
    output = output[:4000]
    if completed.returncode != 0:
        return ToolResult.fail(f"Command exited with status {completed.returncode}: {output}")
    return ToolResult.ok(f"Command completed: {' '.join(argv)}",
                         {"output": output, "argv": argv})


def register_tools(registry, policy: SecurityPolicy) -> None:
    from core.tooling import Tool
    registry.register(Tool(
        "explain_command", "Explain a validated terminal command without running it.",
        explain_command, {"command": {"type": "string", "description": "Command to explain"}},
    ))
    registry.register(Tool(
        "run_command", "Run an allowlisted, read-only terminal command.",
        lambda command: run_command(command, policy),
        {"command": {"type": "string", "description": "Allowlisted command line"}},
        risk="medium", needs_confirmation=True,
    ))
