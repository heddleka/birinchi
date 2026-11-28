"""Safe application control: launch, close, focus and report status."""

from __future__ import annotations

import re
import shutil
import subprocess
from typing import Iterable

import psutil

from core.tooling import ToolError, ToolResult

APP_ALIASES: dict[str, tuple[str, ...]] = {
    "browser": ("firefox", "google-chrome", "chromium", "chromium-browser", "brave-browser"),
    "firefox": ("firefox",),
    "chrome": ("google-chrome", "chromium", "chromium-browser"),
    "file manager": ("nautilus", "nemo", "caja", "thunar"),
    "files": ("nautilus", "nemo", "caja", "thunar"),
    "terminal": ("gnome-terminal", "kgx", "konsole", "xfce4-terminal"),
    "code": ("code", "codium"),
    "vscode": ("code", "codium"),
    "settings": ("gnome-control-center", "systemsettings"),
    "calculator": ("gnome-calculator", "kcalc", "galculator"),
    "text editor": ("gnome-text-editor", "gedit", "mousepad"),
    "music": ("rhythmbox", "totem"),
    "mail": ("thunderbird",),
    "camera": ("cheese",),
}
SAFE_BINARY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")
ALL_BINARIES = {binary for group in APP_ALIASES.values() for binary in group}


def normalize(name: str) -> str:
    return re.sub(r"\s+", " ", str(name).strip().lower())


def installed_binaries() -> dict[str, str]:
    """Map known application names to binaries available on this machine."""
    found: dict[str, str] = {}
    for alias, binaries in APP_ALIASES.items():
        for binary in binaries:
            if shutil.which(binary):
                found[alias] = binary
                break
    return found


def resolve_application(name: str) -> str | None:
    key = normalize(name)
    binaries = APP_ALIASES.get(key)
    if binaries is None:
        if SAFE_BINARY.fullmatch(key) and key in ALL_BINARIES:
            binaries = (key,)
        else:
            return None
    for binary in binaries:
        if shutil.which(binary):
            return binary
    return None


def open_application(name: str) -> ToolResult:
    binary = resolve_application(name)
    if not binary:
        known = ", ".join(sorted(installed_binaries())) or "none detected"
        return ToolResult.fail(
            f"Application '{name}' is not available or not in the safe allowlist. "
            f"Available: {known}"
        )
    try:
        subprocess.Popen([binary], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError as exc:
        return ToolResult.fail(f"Could not launch {binary}: {exc}")
    return ToolResult.ok(f"Launched {binary}.", {"binary": binary})


def _matching_processes(name: str) -> list[psutil.Process]:
    binary = resolve_application(name) or normalize(name)
    target = binary.split("/")[-1].lower()
    matches: list[psutil.Process] = []
    for proc in psutil.process_iter(["name", "cmdline"]):
        try:
            proc_name = (proc.info.get("name") or "").lower()
            cmdline = " ".join(proc.info.get("cmdline") or []).lower()
            if target in proc_name or target in cmdline:
                matches.append(proc)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return matches


def close_application(name: str) -> ToolResult:
    matches = _matching_processes(name)
    if not matches:
        return ToolResult.fail(f"No running process found for '{name}'")
    closed = 0
    for proc in matches:
        try:
            proc.terminate()
            closed += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return ToolResult.ok(f"Requested close for {closed} process(es) matching '{name}'.",
                         {"closed": closed})


def switch_application(name: str) -> ToolResult:
    """Focus a window via wmctrl/xdotool when available."""
    tool = "wmctrl" if shutil.which("wmctrl") else ("xdotool" if shutil.which("xdotool") else "")
    if not tool:
        return ToolResult.fail(
            "Window switching needs wmctrl or xdotool, which are not installed. "
            "Install one with 'sudo apt install wmctrl' to enable this feature."
        )
    key = normalize(name)
    args = [tool, "-a", key] if tool == "wmctrl" else [tool, "search", "--name", key, "windowactivate"]
    try:
        completed = subprocess.run(args, capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return ToolResult.fail(f"Window switch failed: {exc}")
    if completed.returncode != 0:
        return ToolResult.fail(f"No window matching '{name}' was found")
    return ToolResult.ok(f"Switched to '{name}'.")


def application_status(name: str = "") -> ToolResult:
    if not name:
        rows = [
            {"name": alias, "binary": binary, "running": bool(_matching_processes(alias))}
            for alias, binary in sorted(installed_binaries().items())
        ]
        return ToolResult.ok(f"{len(rows)} known applications detected.", {"applications": rows})
    matches = _matching_processes(name)
    return ToolResult.ok(
        f"'{name}': {len(matches)} running process(es).",
        {"processes": [{"pid": p.pid, "name": p.name()} for p in matches[:20]]},
    )


def register_tools(registry, *, close_confirmation: bool = True) -> None:
    from core.tooling import Tool
    registry.register(Tool(
        "open_application", "Launch an installed, allowlisted desktop application.",
        open_application, {"name": {"type": "string", "description": "Application name or alias"}},
        examples=["open firefox", "open the file manager"],
    ))
    registry.register(Tool(
        "close_application", "Close an application by name (may lose unsaved work).",
        close_application, {"name": {"type": "string", "description": "Application name"}},
        risk="medium", needs_confirmation=close_confirmation,
    ))
    registry.register(Tool(
        "switch_application", "Focus an already open application window.",
        switch_application, {"name": {"type": "string", "description": "Application name"}},
    ))
    registry.register(Tool(
        "application_status", "Report installed applications or whether one is running.",
        application_status, {"name": {"type": "string", "description": "Optional application name", "default": ""}},
    ))
