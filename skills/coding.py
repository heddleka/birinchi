"""Read-only developer helpers."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from core.security import SecurityPolicy
from core.tooling import ToolResult


def git_status(path: str = ".", policy: SecurityPolicy | None = None) -> ToolResult:
    policy = policy or SecurityPolicy()
    if policy.is_sensitive(path) or not policy.in_sandbox(path):
        return ToolResult.fail("Path is outside the allowed roots")
    if not shutil.which("git"):
        return ToolResult.fail("git is not installed")
    folder = Path(path).expanduser().resolve()
    try:
        result = subprocess.run(["git", "status", "--short"], cwd=str(folder),
                                capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return ToolResult.fail(f"git status failed: {exc}")
    if result.returncode != 0:
        return ToolResult.fail(result.stderr.strip() or "Not a git repository")
    return ToolResult.ok("Git status:", {"output": result.stdout[:2000] or "(clean)"})


def find_python_files(path: str = ".", policy: SecurityPolicy | None = None,
                      limit: int = 30) -> ToolResult:
    policy = policy or SecurityPolicy()
    if policy.is_sensitive(path) or not policy.in_sandbox(path):
        return ToolResult.fail("Path is outside the allowed roots")
    folder = Path(path).expanduser().resolve()
    found = []
    for item in folder.rglob("*.py"):
        if policy.is_sensitive(item) or any(
            part in {".venv", "__pycache__", ".git", "node_modules"} for part in item.parts
        ):
            continue
        found.append(str(item))
        if len(found) >= limit:
            break
    return ToolResult.ok(f"Found {len(found)} Python file(s).", {"files": found})


def register_tools(registry, policy: SecurityPolicy) -> None:
    from core.tooling import Tool
    registry.register(Tool("git_status", "Show read-only git status for a project folder.",
                           lambda path=".": git_status(path, policy),
                           {"path": {"type": "string", "description": "Project folder", "default": "."}}))
    registry.register(Tool("find_python_files", "List Python source files in a folder.",
                           lambda path=".": find_python_files(path, policy),
                           {"path": {"type": "string", "description": "Folder", "default": "."}}))
