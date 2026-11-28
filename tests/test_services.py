import pytest

from config import Settings
from core.bootstrap import create_context
from services import startup
from services.health_monitor import run_diagnostics


def test_systemd_unit_content():
    unit = startup.unit_content()
    assert "Restart=always" in unit
    assert "WantedBy=default.target" in unit
    assert "daemon" in unit
    assert "ExecStart=" in unit


def test_ollama_unit_and_dependency(monkeypatch, tmp_path):
    binary = tmp_path / "ollama"
    binary.touch()
    monkeypatch.setattr(startup, "find_ollama", lambda: binary)
    ollama_unit = startup.ollama_unit_content()
    assert "ExecStart=" in ollama_unit and str(binary) in ollama_unit
    assert "serve" in ollama_unit
    assert "Restart=always" in ollama_unit
    assert startup.OLLAMA_SERVICE_NAME in startup.unit_content()


def test_startup_status_is_structured():
    result = startup.status()
    assert "platform" in result
    assert "installed" in result


def test_diagnostics_returns_checks(tmp_path):
    context = create_context(Settings(data_path=str(tmp_path)))
    report = run_diagnostics(context)
    names = {item["name"] for item in report}
    assert {"configuration", "database", "audio backend", "local AI"} <= names
    assert all({"name", "ok", "detail"} <= set(item) for item in report)
