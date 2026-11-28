"""Periodic health checks, lightweight logging and setup diagnostics."""

from __future__ import annotations

import os
import shutil
import subprocess
import threading
from datetime import datetime

import psutil

from core.bootstrap import AppContext
from voice.pipeline import VoicePipeline


class HealthMonitor:
    def __init__(self, context: AppContext, pipeline: VoicePipeline,
                 interval: float = 60.0) -> None:
        self.context = context
        self.pipeline = pipeline
        self.interval = max(5.0, interval)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="birinchi-health", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _log(self, line: str) -> None:
        path = self.context.settings.log_path
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists() and path.stat().st_size > 1_000_000:
                path.replace(path.with_suffix(".log.1"))
            with path.open("a", encoding="utf-8") as handle:
                handle.write(f"{datetime.now().isoformat(timespec='seconds')} {line}\n")
        except OSError:
            pass

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            try:
                payload = {
                    "cpu_percent": psutil.cpu_percent(interval=0.2),
                    "ram_percent": psutil.virtual_memory().percent,
                    "pipeline": self.pipeline.status(),
                    "state": self.context.assistant.state,
                }
                self.context.bus.publish("health", **payload)
                self._log(
                    f"health state={payload['state']} cpu={payload['cpu_percent']:.1f}% "
                    f"ram={payload['ram_percent']:.1f}% pipeline={payload['pipeline']['running']}"
                )
            except Exception as exc:
                self._log(f"health check error: {type(exc).__name__}: {exc}")


def run_diagnostics(context: AppContext) -> list[dict[str, object]]:
    """Return a structured report used by `python main.py diagnose`."""
    checks: list[dict[str, object]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    settings = context.settings
    add("configuration", True, f"loaded from {settings.config_path} (exists={settings.config_path.exists()})")
    try:
        context.memory.db.query("SELECT 1")
        add("database", True, str(settings.database_path))
    except Exception as exc:
        add("database", False, str(exc))
    add("audio backend", bool(shutil.which("arecord")),
        "ALSA arecord available" if shutil.which("arecord") else "arecord missing")
    try:
        completed = subprocess.run(["arecord", "-l"], capture_output=True, text=True, timeout=5)
        count = completed.stdout.count("Subdevice")
        add("microphone", count > 0, f"{count} capture subdevice(s) detected")
    except Exception as exc:
        add("microphone", False, str(exc))
    try:
        import faster_whisper  # noqa: F401
        add("speech recognition", True, "faster-whisper importable")
    except Exception as exc:
        add("speech recognition", False, str(exc))
    try:
        import piper  # noqa: F401
        add("text to speech", True, "Piper importable; spd-say fallback present" if shutil.which("spd-say") else "Piper importable")
    except Exception as exc:
        add("text to speech", False, str(exc))
    brain_status = context.brain.status()
    add("local AI", brain_status.reachable, brain_status.detail or f"model {brain_status.model} present")
    add("model downloaded", brain_status.model_present,
        f"{settings.model} is ready" if brain_status.model_present else
        f"run: ollama pull {settings.model}")
    add("desktop session", bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")),
        f"DISPLAY={os.environ.get('DISPLAY')} WAYLAND_DISPLAY={os.environ.get('WAYLAND_DISPLAY')}")
    from . import startup
    startup_info = startup.status()
    add("automatic startup", bool(startup_info.get("installed")), str(startup_info))
    return checks
