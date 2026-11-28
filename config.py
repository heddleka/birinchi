"""Central configuration for BIRINCHI.

Settings live in a JSON file under the XDG config directory and can be
overridden with ``BIRINCHI_*`` environment variables.  Everything has a safe
default, so a missing or partial config file never prevents startup.
"""

from __future__ import annotations

import copy
import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

APP_NAME = "birinchi"
APP_DISPLAY_NAME = "BIRINCHI"
DEFAULT_WAKE_PHRASE = "hey birinchi"
DEFAULT_RESPONSE = "I'm listening, sir."


def _xdg_env(name: str, fallback: Path) -> Path:
    value = os.environ.get(name)
    return Path(value).expanduser() if value else fallback


def config_dir() -> Path:
    return _xdg_env("XDG_CONFIG_HOME", Path.home() / ".config") / APP_NAME


def data_dir() -> Path:
    return _xdg_env("XDG_DATA_HOME", Path.home() / ".local" / "share") / APP_NAME


def runtime_dir() -> Path:
    return _xdg_env("XDG_RUNTIME_DIR", Path.home() / ".local" / "run") / APP_NAME


@dataclass
class Settings:
    """All user-tunable assistant settings.

    Runtime-only values (paths, derived state) are intentionally kept out of
    the serialized payload where possible.
    """

    wake_phrase: str = DEFAULT_WAKE_PHRASE
    language: str = "uz"
    supported_languages: list[str] = field(default_factory=lambda: ["uz", "en", "ru"])
    default_response: str = DEFAULT_RESPONSE
    assistant_name: str = "Birinchi"

    ollama_host: str = "http://127.0.0.1:11434"
    model: str = "qwen2.5:3b-instruct"
    request_timeout: float = 60.0
    context_messages: int = 12
    temperature: float = 0.3

    stt_model: str = "small"
    wake_model: str = "tiny"
    stt_device: str = "cpu"  # "auto" also supported when a CUDA runtime exists
    language_detection: bool = True

    tts_engine: str = "auto"  # auto | piper | espeak | none
    tts_voice: str = ""  # empty = auto-select by response language
    tts_volume: float = 0.9
    tts_rate: int = 175  # only used by the espeak/spd-say fallback
    speak_responses: bool = True

    audio_backend: str = "auto"  # auto | arecord | sounddevice | file | mock
    audio_device: str = ""
    sample_rate: int = 16000
    mic_sensitivity: float = 1.0  # multiplier for the VAD energy threshold
    silence_timeout: float = 1.1  # seconds of silence that ends an utterance
    max_utterance_seconds: float = 15.0
    wake_similarity: float = 0.72  # fuzzy threshold for STT-verified wake phrase
    wake_chunk_seconds: float = 1.6

    conversation_timeout: float = 45.0  # active window after each wake
    barge_in: bool = True  # allow voice interruption while speaking
    confirm_destructive: bool = True
    confirm_power: bool = True  # reboot / shutdown always require confirmation
    allowed_roots: list[str] = field(default_factory=lambda: ["~"])
    max_tool_output_chars: int = 4000

    history_retention_days: int = 180
    max_stored_conversation_rows: int = 20000
    store_audio: bool = False  # never persist microphone audio by default

    ui_theme: str = "nebula"
    ui_scale: float = 1.0
    show_welcome: bool = True

    data_path: str = ""
    log_level: str = "INFO"
    autostart_ui: bool = False

    # ------------------------------------------------------------------ paths
    @property
    def config_path(self) -> Path:
        return config_dir() / "config.json"

    @property
    def resolved_data_path(self) -> Path:
        return Path(self.data_path).expanduser() if self.data_path else data_dir()

    @property
    def database_path(self) -> Path:
        return self.resolved_data_path / "birinchi.sqlite3"

    @property
    def voice_cache_path(self) -> Path:
        return self.resolved_data_path / "voices"

    @property
    def model_cache_path(self) -> Path:
        return self.resolved_data_path / "models"

    @property
    def log_path(self) -> Path:
        return self.resolved_data_path / "birinchi.log"

    # --------------------------------------------------------------- loading
    @classmethod
    def load(cls, path: Path | str | None = None) -> "Settings":
        target = Path(path).expanduser() if path else config_dir() / "config.json"
        data: dict[str, Any] = {}
        if target.exists():
            try:
                loaded = json.loads(target.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    data = loaded
            except (OSError, json.JSONDecodeError) as exc:
                # Never delete or overwrite an unreadable user config silently.
                raise ValueError(f"Cannot read configuration {target}: {exc}") from exc

        known = {item.name for item in fields(cls)}
        clean = {key: value for key, value in data.items() if key in known}
        settings = cls(**clean)
        settings._apply_environment()
        settings._coerce()
        return settings

    def _apply_environment(self) -> None:
        overrides: dict[str, str] = {
            "BIRINCHI_MODEL": "model",
            "BIRINCHI_OLLAMA_HOST": "ollama_host",
            "BIRINCHI_LANGUAGE": "language",
            "BIRINCHI_WAKE_PHRASE": "wake_phrase",
            "BIRINCHI_AUDIO_BACKEND": "audio_backend",
            "BIRINCHI_AUDIO_DEVICE": "audio_device",
            "BIRINCHI_TTS_VOICE": "tts_voice",
            "BIRINCHI_DATA_DIR": "data_path",
            "BIRINCHI_LOG_LEVEL": "log_level",
            "BIRINCHI_STT_MODEL": "stt_model",
            "BIRINCHI_TTS_ENGINE": "tts_engine",
        }
        for env_name, attr in overrides.items():
            value = os.environ.get(env_name)
            if value:
                setattr(self, attr, value)

    def _coerce(self) -> None:
        self.wake_phrase = str(self.wake_phrase).strip().lower() or DEFAULT_WAKE_PHRASE
        if self.language not in self.supported_languages:
            self.language = "en"
        if self.stt_device not in {"cpu", "auto", "cuda"}:
            self.stt_device = "cpu"
        if self.audio_backend not in {"auto", "arecord", "sounddevice", "file", "mock"}:
            self.audio_backend = "auto"
        self.sample_rate = max(8000, min(48000, int(self.sample_rate)))
        self.mic_sensitivity = max(0.1, min(10.0, float(self.mic_sensitivity)))
        self.context_messages = max(1, min(100, int(self.context_messages)))
        self.tts_volume = max(0.0, min(1.0, float(self.tts_volume)))
        self.allowed_roots = [str(Path(r).expanduser()) for r in self.allowed_roots] or ["~"]

    # --------------------------------------------------------------- saving
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def save(self, path: Path | str | None = None) -> Path:
        target = Path(path).expanduser() if path else self.config_path
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = copy.deepcopy(self.to_dict())
        # Environment overrides are runtime-only; don't persist them into the
        # user's configuration file.
        for key, value in list(payload.items()):
            default = getattr(type(self)(), key)
            if isinstance(value, str) and os.environ.get(f"BIRINCHI_{key.upper()}") and value != default:
                payload[key] = default
        tmp = target.with_suffix(target.suffix + ".tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(target)
        return target

    def update(self, values: dict[str, Any]) -> None:
        known = {item.name for item in fields(self)}
        for key, value in values.items():
            if key in known:
                setattr(self, key, value)
        self._coerce()

    def public_dict(self) -> dict[str, Any]:
        """Config safe to show in the UI or logs (no secrets by design)."""
        safe = self.to_dict()
        safe["ollama_host"] = self.ollama_host
        return safe
