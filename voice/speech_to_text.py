"""Local speech recognition with lazy model loading (faster-whisper)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from config import Settings

import numpy as np

from .audio import bytes_to_samples


@dataclass
class Transcription:
    text: str
    language: str = ""
    duration: float = 0.0


class SpeechToText:
    """Loads models only when first used; CPU int8 by default."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._models: dict[str, object] = {}

    def load(self, model_name: str | None = None):
        name = model_name or self.settings.stt_model
        if name in self._models:
            return self._models[name]
        from faster_whisper import WhisperModel

        device = self.settings.stt_device
        if device == "auto":
            device = "cpu"  # verified hardware has no working NVIDIA runtime
        compute_type = "int8" if device == "cpu" else "float16"
        cache = Path(self.settings.model_cache_path)
        cache.mkdir(parents=True, exist_ok=True)
        model = WhisperModel(name, device=device, compute_type=compute_type,
                             download_root=str(cache))
        self._models[name] = model
        return model

    def transcribe(self, pcm: bytes, language: str | None = None,
                   model_name: str | None = None) -> Transcription:
        if not pcm:
            return Transcription("")
        samples = np.asarray(bytes_to_samples(pcm), dtype=np.float32) / 32768.0
        if samples.size == 0:
            return Transcription("")
        model = self.load(model_name)
        segments, info = model.transcribe(
            samples,
            language=language or (None if self.settings.language_detection else self.settings.language),
            beam_size=1,
            vad_filter=False,
        )
        text = " ".join(segment.text.strip() for segment in segments if segment.text.strip())
        return Transcription(text.strip(), getattr(info, "language", "") or "",
                             float(getattr(info, "duration", 0.0) or 0.0))

    def unload_all(self) -> None:
        self._models.clear()


class FakeSpeechToText:
    """Deterministic STT stub for tests and hardware-free operation."""

    def __init__(self, responses: list[str] | None = None, language: str = "en") -> None:
        self.responses = list(responses or [])
        self.language = language
        self.calls: list[tuple[bytes, str | None, str | None]] = []

    def transcribe(self, pcm: bytes, language: str | None = None,
                   model_name: str | None = None) -> Transcription:
        self.calls.append((pcm, language, model_name))
        text = self.responses.pop(0) if self.responses else ""
        return Transcription(text, language or self.language, len(pcm) / 32000.0)

    def unload_all(self) -> None:
        pass
