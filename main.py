#!/usr/bin/env python3
"""BIRINCHI — local-first personal AI voice assistant.

Usage:
    python main.py              launch the desktop UI (default)
    python main.py daemon       run headless in the background
    python main.py status       print assistant status as JSON
    python main.py diagnose     run environment checks
    python main.py startup enable|disable|status
    python main.py tests        run the test suite
"""

from __future__ import annotations

import argparse
import json
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from config import APP_DISPLAY_NAME, Settings
from core.bootstrap import create_context
from voice.pipeline import VoicePipeline


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="birinchi", description="BIRINCHI personal AI assistant")
    parser.add_argument("command", nargs="?", default="ui",
                        choices=["ui", "daemon", "status", "diagnose", "startup", "tests", "version"])
    parser.add_argument("action", nargs="?", default=None,
                        help="startup action: enable, disable, status, enable-ui, disable-ui")
    parser.add_argument("--config", help="path to an alternate config.json")
    parser.add_argument("--no-voice", action="store_true", help="start the UI without microphone")
    return parser


def run_ui(settings: Settings, no_voice: bool = False) -> int:
    from interface.window import launch_window
    from voice.audio import MockAudioSource
    from voice.text_to_speech import MockTextToSpeech

    context = create_context(settings)
    if no_voice:
        pipeline = VoicePipeline(context, source=MockAudioSource([]), tts=MockTextToSpeech())
    else:
        pipeline = VoicePipeline(context)
    return launch_window(context, pipeline)


def run_daemon(settings: Settings) -> int:
    from services.health_monitor import HealthMonitor

    context = create_context(settings)
    pipeline = VoicePipeline(context)
    monitor = HealthMonitor(context, pipeline)
    stop = threading.Event()

    def handle_signal(signum, frame):
        stop.set()

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    context.bus.subscribe("shutdown", lambda event: stop.set())
    context.bus.subscribe("restart", lambda event: stop.set())
    monitor.start()
    pipeline.start()
    print(f"{APP_DISPLAY_NAME} daemon running. Wake phrase: {settings.wake_phrase}", flush=True)
    try:
        while not stop.wait(0.5):
            pass
    finally:
        pipeline.stop()
        monitor.stop()
        context.close()
    return 0


def run_status(settings: Settings) -> int:
    context = create_context(settings)
    status = context.status()
    status["config_path"] = str(settings.config_path)
    status["database_path"] = str(settings.database_path)
    print(json.dumps(status, indent=2, ensure_ascii=False))
    return 0


def run_diagnose(settings: Settings) -> int:
    from services.health_monitor import run_diagnostics

    context = create_context(settings)
    report = run_diagnostics(context)
    for item in report:
        mark = "OK  " if item["ok"] else "FAIL"
        print(f"[{mark}] {item['name']}: {item['detail']}")
    print(json.dumps({"all_ok": all(item["ok"] for item in report)}, indent=2))
    return 0 if all(item["ok"] for item in report) else 1


def run_startup(settings: Settings, action: str | None) -> int:
    from services import startup

    if action is None:
        print("Usage: python main.py startup {enable|disable|status|enable-ui|disable-ui}")
        return 2
    handlers = {
        "enable": lambda: startup.enable(settings),
        "disable": lambda: startup.disable(settings),
        "status": lambda: startup.status(),
        "enable-ui": lambda: startup.enable_ui(settings),
        "disable-ui": lambda: startup.disable_ui(settings),
    }
    handler = handlers.get(action)
    if not handler:
        print(f"Unknown startup action: {action}")
        return 2
    result = handler()
    print(result if isinstance(result, str) else json.dumps(result, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    settings = Settings.load(args.config) if args.config else Settings.load()
    if args.command == "version":
        print("BIRINCHI 1.0.0")
        return 0
    if args.command == "tests":
        return subprocess.run([sys.executable, "-m", "pytest"], cwd=Path(__file__).parent).returncode
    if args.command == "ui":
        return run_ui(settings, args.no_voice)
    if args.command == "daemon":
        return run_daemon(settings)
    if args.command == "status":
        return run_status(settings)
    if args.command == "diagnose":
        return run_diagnose(settings)
    if args.command == "startup":
        return run_startup(settings, args.action)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
