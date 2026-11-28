"""Energy-based voice activity detection with an adaptive noise floor."""

from __future__ import annotations

import math
import struct
import threading
import time
from collections import deque
from typing import Iterator

from .audio import AudioSource, bytes_to_samples

FRAME_SECONDS = 0.02


def rms_dbfs(frame: bytes) -> float:
    samples = bytes_to_samples(frame)
    if not samples:
        return -100.0
    rms = math.sqrt(sum(sample * sample for sample in samples) / len(samples))
    return 20.0 * math.log10(max(rms, 1.0) / 32768.0)


class VoiceActivityDetector:
    """Lightweight VAD: no model loading, constant memory, CPU-friendly."""

    def __init__(self, sample_rate: int = 16000, sensitivity: float = 1.0,
                 silence_timeout: float = 1.1, max_seconds: float = 15.0) -> None:
        self.sample_rate = sample_rate
        self.frame_size = max(1, int(sample_rate * FRAME_SECONDS)) * 2
        self.sensitivity = max(0.1, min(10.0, sensitivity))
        self.silence_timeout = max(0.1, silence_timeout)
        self.max_seconds = max(1.0, max_seconds)
        self.noise_floor = -50.0
        self._lock = threading.Lock()

    def threshold(self) -> float:
        base = -42.0 + 8.0 * math.log2(self.sensitivity)
        return max(base, self.noise_floor + 9.0)

    def is_speech(self, frame: bytes) -> bool:
        if len(frame) < 2:
            return False
        level = rms_dbfs(frame)
        with self._lock:
            speech = level > self.threshold()
            if not speech:
                self.noise_floor = 0.98 * self.noise_floor + 0.02 * level
            return speech

    def contains_speech(self, audio: bytes, min_ratio: float = 0.05) -> bool:
        frames = [audio[i:i + self.frame_size] for i in range(0, len(audio), self.frame_size)]
        if not frames:
            return False
        hits = sum(1 for frame in frames if self.is_speech(frame))
        return hits / len(frames) >= min_ratio

    def iter_utterances(self, source: AudioSource,
                        stop_event: threading.Event | None = None,
                        idle_timeout: float | None = None) -> Iterator[bytes]:
        """Yield complete utterances from a blocking audio source."""
        started = time.monotonic()
        pre_roll: deque[bytes] = deque(maxlen=6)
        collected: list[bytes] = []
        silent_frames = 0
        speech_frames = 0
        while stop_event is None or not stop_event.is_set():
            try:
                frame = source.read(self.frame_size)
            except Exception:
                return
            if not frame:
                break
            speech = self.is_speech(frame)
            if speech:
                if not collected:
                    collected.extend(pre_roll)
                collected.append(frame)
                speech_frames += 1
                silent_frames = 0
            else:
                pre_roll.append(frame)
                if collected:
                    collected.append(frame)
                    silent_frames += 1
                    duration = len(collected) / (self.sample_rate * 2)
                    if (silent_frames * FRAME_SECONDS >= self.silence_timeout
                            or duration >= self.max_seconds):
                        yield b"".join(collected)
                        collected = []
                        silent_frames = 0
                        speech_frames = 0
            if speech_frames == 0:
                if idle_timeout and time.monotonic() - started > idle_timeout:
                    return
                if len(pre_roll) > 2000:  # defensive memory bound
                    pre_roll.clear()
        if collected and speech_frames:
            yield b"".join(collected)


def make_tone(seconds: float, frequency: float = 440.0, sample_rate: int = 16000,
              amplitude: int = 12000) -> bytes:
    """Generate deterministic PCM speech-like audio for tests."""
    count = int(seconds * sample_rate)
    return b"".join(
        struct.pack("<h", int(amplitude * math.sin(2 * math.pi * frequency * i / sample_rate)))
        for i in range(count)
    )
