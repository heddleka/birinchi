"""Lightweight, configurable wake-phrase detection using a tiny local STT model.

The wake listener gates transcription with energy-based VAD and uses only a
tiny int8 model, so no large LLM is loaded while idle.
"""

from __future__ import annotations

import re
import threading
from difflib import SequenceMatcher
from typing import Callable

from config import DEFAULT_WAKE_PHRASE, Settings

from .audio import AudioSource
from .speech_to_text import SpeechToText
from .voice_activity import VoiceActivityDetector

ALIASES = {
    "hi": "hey", "hay": "hey", "heyya": "hey",
    "birinchy": "birinchi", "birinchiy": "birinchi", "birinci": "birinchi",
    "биринчи": "birinchi", "привет": "hey", "assalomu": "hey",
}

# Whole-name variants observed from the tiny int8 STT model.  A spoken name is
# often transcribed with a "buren/chee" splitting, so token-level fuzzy matching
# alone is too strict.  Only applied to the default phrase; custom phrases keep
# their own literal meaning.
WAKE_VARIANTS: tuple[tuple[str, ...], ...] = (
    ("birinchi",), ("birenchi",), ("burenchi",), ("birinchy",),
    ("birin", "chi"), ("birin", "chee"),
    ("biren", "chi"), ("biren", "chee"),
    ("buren", "chi"), ("buren", "chee"), ("buran", "chee"),
)


def normalize_text(text: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", str(text).lower())
    tokens = [ALIASES.get(token, token) for token in cleaned.split()]
    return " ".join(tokens)


class WakeDetector:
    def __init__(self, settings: Settings, stt: SpeechToText,
                 vad: VoiceActivityDetector | None = None) -> None:
        self.settings = settings
        self.stt = stt
        self.vad = vad or VoiceActivityDetector(
            settings.sample_rate, settings.mic_sensitivity, settings.silence_timeout
        )
        self.phrase = normalize_text(settings.wake_phrase)
        self._variants = self._select_variants()

    def set_phrase(self, phrase: str) -> None:
        self.phrase = normalize_text(phrase)
        self._variants = self._select_variants()

    def _select_variants(self) -> tuple[tuple[str, ...], ...]:
        """Return name variants only when the default wake phrase is in use."""
        if self.phrase == normalize_text(DEFAULT_WAKE_PHRASE):
            return WAKE_VARIANTS
        return ()

    def _contains_variant(self, tokens: list[str]) -> bool:
        for variant in self._variants:
            width = len(variant)
            if width <= len(tokens) and any(
                tuple(tokens[index:index + width]) == variant
                for index in range(len(tokens) - width + 1)
            ):
                return True
        return False

    def matches(self, transcript: str) -> bool:
        text = normalize_text(transcript)
        if not text or not self.phrase:
            return False
        phrase_tokens = self.phrase.split()
        text_tokens = text.split()
        if all(token in text_tokens for token in phrase_tokens):
            return True
        # Fuzzy path handles imperfect transcriptions ("hey birinchi" -> "hi birinch").
        ratio = SequenceMatcher(None, self.phrase, text).ratio()
        if ratio >= self.settings.wake_similarity or self._contains_variant(text_tokens):
            return True
        if len(phrase_tokens) > 1:
            key = phrase_tokens[-1]
            return any(SequenceMatcher(None, key, token).ratio() >= 0.82
                       for token in text_tokens)
        return ratio >= self.settings.wake_similarity

    def listen(self, source: AudioSource, stop_event: threading.Event,
               on_wake: Callable[[str], None]) -> bool:
        """Block until the phrase is detected or stop_event is set."""
        source.open()
        while not stop_event.is_set():
            chunk = source.read_seconds(self.settings.wake_chunk_seconds, self.settings.sample_rate)
            if not chunk or stop_event.is_set():
                break
            if not self.vad.contains_speech(chunk):
                continue
            try:
                transcript = self.stt.transcribe(chunk, model_name=self.settings.wake_model).text
            except Exception:
                continue  # transient model/audio errors must not kill the service
            if self.matches(transcript):
                on_wake(transcript)
                return True
        return False
