"""Automatic startup integration (systemd user on Linux, Startup folder on Windows)."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from config import Settings

SERVICE_NAME = "birinchi.service"
OLLAMA_SERVICE_NAME = "birinchi-ollama.service"


def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _python() -> Path:
    candidate = _project_root() / ".venv" / "bin" / "python"
    return candidate if candidate.exists() else Path(__import__("sys").executable)


def unit_path() -> Path:
    return Path.home() / ".config" / "systemd" / "user" / SERVICE_NAME


def ollama_unit_path() -> Path:
    return Path.home() / ".config" / "systemd" / "user" / OLLAMA_SERVICE_NAME


def find_ollama() -> Path | None:
    """Locate the Ollama binary, including a user-local install outside PATH."""
    found = shutil.which("ollama")
    if found:
        return Path(found)
    local = Path.home() / ".local" / "bin" / "ollama"
    return local if local.is_file() and os.access(local, os.X_OK) else None


def ollama_unit_content() -> str:
    binary = find_ollama()
    if binary is None:
        return ""
    return f"""[Unit]
Description=BIRINCHI local Ollama inference server
After=network.target

[Service]
Type=simple
ExecStart={binary} serve
Environment=OLLAMA_HOST=127.0.0.1:11434
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
"""


def unit_content() -> str:
    root = _project_root()
    python = _python()
    ollama_dependency = ""
    if find_ollama() is not None:
        ollama_dependency = f"Wants={OLLAMA_SERVICE_NAME}\nAfter={OLLAMA_SERVICE_NAME}\n"
    return f"""[Unit]
Description=BIRINCHI Personal AI Assistant
After=graphical-session.target sound.target
Wants=graphical-session.target
{ollama_dependency}

[Service]
Type=simple
WorkingDirectory={root}
ExecStart={python} {root / 'main.py'} daemon
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=default.target
"""


def _backup_existing(path: Path, content: str) -> None:
    if path.exists() and path.read_text(encoding="utf-8") != content:
        stamp = datetime.now().strftime("%Y%m%d%H%M%S")
        backup = path.with_name(path.name + f".bak-{stamp}")
        path.replace(backup)
        return
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)


def enable(settings: Settings | None = None) -> str:
    if platform.system() == "Windows":
        return enable_windows()
    if not shutil.which("systemctl"):
        return "systemd user services are unavailable on this system"
    path = unit_path()
    content = unit_content()
    _backup_existing(path, content)
    ollama_note = ""
    if ollama_unit_content():
        ollama_path = ollama_unit_path()
        _backup_existing(ollama_path, ollama_unit_content())
        ollama_path.write_text(ollama_unit_content(), encoding="utf-8")
        ollama_note = f" and local Ollama service ({ollama_path})"
    path.write_text(content, encoding="utf-8")
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
    if ollama_note:
        subprocess.run(["systemctl", "--user", "enable", "--now", OLLAMA_SERVICE_NAME], check=False)
    subprocess.run(["systemctl", "--user", "enable", "--now", SERVICE_NAME], check=False)
    return f"Enabled BIRINCHI background service: {path}{ollama_note}"


def disable(settings: Settings | None = None) -> str:
    if platform.system() == "Windows":
        return disable_windows()
    if not shutil.which("systemctl"):
        return "systemd user services are unavailable on this system"
    subprocess.run(["systemctl", "--user", "disable", "--now", SERVICE_NAME], check=False)
    path = unit_path()
    if path.exists():
        path.unlink()
    ollama_path = ollama_unit_path()
    if ollama_path.exists():
        subprocess.run(["systemctl", "--user", "disable", "--now", OLLAMA_SERVICE_NAME], check=False)
        ollama_path.unlink()
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
    return "Disabled BIRINCHI background service (configuration and data preserved)."


def status() -> dict[str, object]:
    if platform.system() == "Windows":
        return {"platform": "windows", "startup_script": str(windows_script())}
    result = {
        "platform": "linux",
        "unit_file": str(unit_path()),
        "installed": unit_path().exists(),
        "ollama_unit_file": str(ollama_unit_path()),
        "ollama_installed": ollama_unit_path().exists(),
        "ollama_binary": str(find_ollama()) if find_ollama() else None,
    }
    if shutil.which("systemctl"):
        for name, key in ((SERVICE_NAME, "systemd"), (OLLAMA_SERVICE_NAME, "ollama_systemd")):
            completed = subprocess.run(
                ["systemctl", "--user", "show", name,
                 "--property=LoadState,ActiveState,SubState,MainPID,NRestarts"],
                capture_output=True, text=True, check=False,
            )
            result[key] = dict(
                line.split("=", 1) for line in completed.stdout.splitlines() if "=" in line
            )
    return result


def enable_ui(settings: Settings) -> str:
    """Optional: show the full UI automatically after graphical login."""
    directory = Path.home() / ".config" / "autostart"
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "birinchi.desktop"
    desktop = f"""[Desktop Entry]
Type=Application
Name=BIRINCHI
Comment=Personal AI assistant interface
Exec={_python()} {_project_root() / 'main.py'} ui
X-GNOME-Autostart-enabled=true
NoDisplay=false
"""
    _backup_existing(target, desktop)
    target.write_text(desktop, encoding="utf-8")
    return f"Enabled desktop UI autostart: {target}"


def disable_ui(settings: Settings | None = None) -> str:
    target = Path.home() / ".config" / "autostart" / "birinchi.desktop"
    if target.exists():
        target.unlink()
    return "Disabled desktop UI autostart."


def windows_script() -> Path:
    return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / \
        "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "birinchi.bat"


def enable_windows() -> str:
    script = windows_script()
    script.parent.mkdir(parents=True, exist_ok=True)
    python = _project_root() / ".venv" / "Scripts" / "python.exe"
    command = f'@echo off\r\nstart "" "{python}" "{_project_root() / "main.py"}" daemon\r\n'
    _backup_existing(script, command)
    script.write_text(command, encoding="utf-8")
    return f"Created Windows startup script: {script}"


def disable_windows() -> str:
    script = windows_script()
    if script.exists():
        script.unlink()
    return "Removed Windows startup script."
