"""Offline text-to-speech with Piper, plus an espeak/spd-say fallback."""

from __future__ import annotations

import io
import shutil
import subprocess
import threading
import wave
from pathlib import Path

import requests

from config import Settings, runtime_dir
from core.security import SecurityPolicy

VOICE_CATALOG: dict[str, str] = {
    "en_US-amy-low": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/low/en_US-amy-low.onnx",
    "en_US-amy-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium/en_US-amy-medium.onnx",
    "ru_RU-irina-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ru/ru_RU/irina/medium/ru_RU-irina-medium.onnx",
}
LANGUAGE_VOICE = {"en": "en_US-amy-low", "ru": "ru_RU-irina-medium",
                  "uz": "ru_RU-irina-medium"}  # Piper has no Uzbek voice; documented limitation


class TextToSpeech:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._voices: dict[str, object] = {}
        self._stop = threading.Event()
        self._process: subprocess.Popen | None = None
        self.last_error = ""

    def stop(self) -> None:
        self._stop.set()
        if self._process and self._process.poll() is None:
            self._process.terminate()

    def _voice_path(self, language: str) -> Path | None:
        cache = Path(self.settings.voice_cache_path)
        cache.mkdir(parents=True, exist_ok=True)
        requested = self.settings.tts_voice.strip()
        if requested:
            candidate = Path(requested).expanduser()
            if candidate.exists():
                return candidate
            if requested in VOICE_CATALOG:
                return self._download_voice(requested, VOICE_CATALOG[requested], cache)
            return None
        key = LANGUAGE_VOICE.get(language, LANGUAGE_VOICE["en"])
        return self._download_voice(key, VOICE_CATALOG[key], cache)

    @staticmethod
    def _download_voice(key: str, url: str, cache: Path) -> Path | None:
        """Fetch model and config independently, with retries and safe temp files."""
        target = cache / f"{key}.onnx"
        config = cache / f"{key}.onnx.json"
        minimum = {target: 1000, config: 20}
        for source, destination in ((url, target), (url + ".json", config)):
            if destination.exists() and destination.stat().st_size >= minimum[destination]:
                continue
            temp = destination.with_name(destination.name + ".part")
            for attempt in range(3):
                temp.unlink(missing_ok=True)
                try:
                    with requests.get(source, stream=True, timeout=(30, 180)) as response:
                        response.raise_for_status()
                        with temp.open("wb") as handle:
                            for chunk in response.iter_content(chunk_size=1024 * 256):
                                if chunk:
                                    handle.write(chunk)
                    if temp.stat().st_size >= minimum[destination]:
                        temp.replace(destination)
                        break
                except (requests.RequestException, OSError):
                    continue
                temp.unlink(missing_ok=True)
            else:
                temp.unlink(missing_ok=True)
                return None
        return target

    def _load_voice(self, model_path: Path):
        if str(model_path) in self._voices:
            return self._voices[str(model_path)]
        from piper import PiperVoice
        voice = PiperVoice.load(model_path, config_path=Path(str(model_path) + ".json"),
                                use_cuda=False)
        self._voices[str(model_path)] = voice
        return voice

    @staticmethod
    def _build_wav(chunks) -> bytes | None:
        buffer = io.BytesIO()
        writer = None
        for chunk in chunks:
            if writer is None:
                writer = wave.open(buffer, "wb")
                writer.setnchannels(chunk.sample_channels)
                writer.setsampwidth(chunk.sample_width)
                writer.setframerate(chunk.sample_rate)
            writer.writeframes(chunk.audio_int16_bytes)
        if writer is None:
            return None
        writer.close()
        return buffer.getvalue()

    def _play_wav(self, wav_bytes: bytes) -> bool:
        player = shutil.which("aplay")
        if not player:
            return False
        runtime_dir().mkdir(parents=True, exist_ok=True)
        temp = runtime_dir() / "birinchi-speech.wav"
        temp.write_bytes(wav_bytes)
        try:
            self._process = subprocess.Popen([player, "-q", str(temp)],
                                             stdout=subprocess.DEVNULL,
                                             stderr=subprocess.DEVNULL)
            while self._process.poll() is None:
                if self._stop.wait(0.05):
                    self._process.terminate()
                    break
            return not self._stop.is_set()
        finally:
            self._process = None
            temp.unlink(missing_ok=True)

    def _speak_espeak(self, text: str, language: str) -> bool:
        if not shutil.which("spd-say"):
            self.last_error = "No speech synthesizer is available"
            return False
        code = {"uz": "uz", "ru": "ru", "en": "en"}.get(language, "en")
        try:
            self._process = subprocess.Popen(["spd-say", "-l", code, "-w", text],
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            while self._process.poll() is None:
                if self._stop.wait(0.05):
                    self._process.terminate()
                    break
            return not self._stop.is_set()
        finally:
            self._process = None

    def speak(self, text: str, language: str = "en",
              stop_event: threading.Event | None = None) -> bool:
        """Speak text offline. Returns True only if audio was actually played."""
        text = SecurityPolicy.redact(str(text)).strip()
        if not text or not self.settings.speak_responses:
            return True
        if stop_event is not None:
            self._stop = stop_event
        else:
            self._stop = threading.Event()
        self._stop.clear()
        if self.settings.tts_engine == "none":
            return False
        if self.settings.tts_engine != "espeak":
            model_path = self._voice_path(language)
            if model_path:
                try:
                    from piper import SynthesisConfig
                    voice = self._load_voice(model_path)
                    chunks = voice.synthesize(text, syn_config=SynthesisConfig(
                        volume=self.settings.tts_volume,
                        length_scale=max(0.5, min(2.0, 175 / max(1, self.settings.tts_rate))),
                    ))
                    wav = self._build_wav(chunks)
                    if wav and self._play_wav(wav):
                        return True
                except Exception as exc:  # model/backend problems must not crash voice loop
                    self.last_error = str(exc)
        return self._speak_espeak(text, language)

    def capabilities(self) -> dict[str, object]:
        return {
            "piper_available": bool(shutil.which("aplay")) and "piper" in self._voices,
            "espeak_available": bool(shutil.which("spd-say")),
            "engine": self.settings.tts_engine,
            "last_error": self.last_error,
        }


class MockTextToSpeech:
    def __init__(self) -> None:
        self.spoken: list[str] = []
        self.stopped = False

    def speak(self, text: str, language: str = "en", stop_event=None) -> bool:
        self.spoken.append(text)
        return True

    def stop(self) -> None:
        self.stopped = True

    def capabilities(self) -> dict[str, object]:
        return {"engine": "mock", "spoken": len(self.spoken)}
