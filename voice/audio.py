"""Audio input abstractions.

Linux uses ALSA's ``arecord`` directly, so BIRINCHI does not require the
system PortAudio library. Optional backends are imported lazily.
"""

from __future__ import annotations

import os
import queue
import shutil
import struct
import subprocess
import threading
import time
import wave
from pathlib import Path
from typing import Iterator

from config import Settings

SAMPLE_WIDTH = 2  # signed 16-bit mono


class AudioError(RuntimeError):
    pass


def bytes_to_samples(data: bytes) -> tuple[int, ...]:
    count = len(data) // SAMPLE_WIDTH
    return struct.unpack(f"<{count}h", data[:count * SAMPLE_WIDTH])


class AudioSource:
    """Common interface for microphone-like byte streams."""

    name = "base"

    def open(self) -> None:
        return None

    def read(self, size: int) -> bytes:
        raise NotImplementedError

    def close(self) -> None:
        return None

    def read_seconds(self, seconds: float, sample_rate: int) -> bytes:
        target = int(max(0.0, seconds) * sample_rate) * SAMPLE_WIDTH
        chunks: list[bytes] = []
        received = 0
        while received < target:
            block = self.read(min(4096, target - received))
            if not block:
                break
            chunks.append(block)
            received += len(block)
        return b"".join(chunks)


class ARecordSource(AudioSource):
    """Stream raw PCM from ALSA without extra native Python packages."""

    name = "arecord"

    def __init__(self, sample_rate: int = 16000, device: str = "") -> None:
        self.sample_rate = sample_rate
        self.device = device
        self.process: subprocess.Popen[bytes] | None = None

    def open(self) -> None:
        if self.process and self.process.poll() is None:
            return
        if not shutil.which("arecord"):
            raise AudioError("arecord is not installed")
        command = ["arecord", "-q", "-t", "raw", "-f", "S16_LE", "-c", "1",
                   "-r", str(self.sample_rate)]
        if self.device:
            command += ["-D", self.device]
        try:
            self.process = subprocess.Popen(command, stdout=subprocess.PIPE,
                                            stderr=subprocess.DEVNULL, bufsize=SAMPLE_WIDTH * 4096)
        except OSError as exc:
            raise AudioError(f"Could not open microphone: {exc}") from exc

    def read(self, size: int) -> bytes:
        if not self.process or not self.process.stdout:
            raise AudioError("Audio source is not open")
        data = self.process.stdout.read(size)
        if not data:
            raise AudioError("Microphone stream ended")
        return data

    def close(self) -> None:
        if self.process:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
            self.process = None


class SoundDeviceSource(AudioSource):
    """Optional backend using sounddevice (needs system PortAudio)."""

    name = "sounddevice"

    def __init__(self, sample_rate: int = 16000, device: str = "") -> None:
        self.sample_rate = sample_rate
        self.device = device
        self._queue: queue.Queue[bytes] = queue.Queue()
        self._stream = None

    def open(self) -> None:
        try:
            import sounddevice as sd
        except (ImportError, OSError) as exc:
            raise AudioError(f"sounddevice backend unavailable: {exc}") from exc

        def callback(data, frames, time_info, status):  # pragma: no cover - hardware
            self._queue.put(bytes(data))

        kwargs = {"samplerate": self.sample_rate, "channels": 1, "dtype": "int16",
                  "callback": callback, "blocksize": 1024}
        if self.device:
            kwargs["device"] = self.device
        try:
            self._stream = sd.InputStream(**kwargs)
            self._stream.start()
        except Exception as exc:
            raise AudioError(f"Could not open microphone: {exc}") from exc

    def read(self, size: int) -> bytes:
        data = bytearray()
        while len(data) < size:
            if self._queue.empty():
                time.sleep(0.005)
            try:
                data.extend(self._queue.get(timeout=1.0))
            except queue.Empty as exc:
                raise AudioError("Timed out waiting for microphone data") from exc
        return bytes(data[:size])

    def close(self) -> None:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None


class FileAudioSource(AudioSource):
    """Replay a WAV file; useful for deterministic tests and demos."""

    name = "file"

    def __init__(self, path: str | Path, loop: bool = False) -> None:
        self.path = Path(path)
        self.loop = loop
        self._wave = None
        self._lock = threading.Lock()

    def open(self) -> None:
        if self._wave is not None:
            return
        if not self.path.exists():
            raise AudioError(f"Audio file not found: {self.path}")
        self._wave = wave.open(str(self.path), "rb")

    def read(self, size: int) -> bytes:
        with self._lock:
            if self._wave is None:
                self.open()
            assert self._wave is not None
            data = self._wave.readframes(size // SAMPLE_WIDTH)
            if not data and self.loop:
                self._wave.rewind()
                data = self._wave.readframes(size // SAMPLE_WIDTH)
            return data

    def close(self) -> None:
        if self._wave is not None:
            self._wave.close()
            self._wave = None


class MockAudioSource(AudioSource):
    """Scripted audio source for tests (bytes chunks; empty string = EOF)."""

    name = "mock"

    def __init__(self, chunks: list[bytes] | None = None, silence: bool = True) -> None:
        self.chunks = list(chunks or [])
        self.silence = silence
        self._index = 0
        self.closed = False

    def open(self) -> None:
        self.closed = False

    def read(self, size: int) -> bytes:
        if self._index < len(self.chunks):
            data = self.chunks[self._index]
            self._index += 1
            return data
        if not self.silence:
            return b""
        return b"\x00" * size

    def close(self) -> None:
        self.closed = True


def create_audio_source(settings: Settings, path: str | Path | None = None) -> AudioSource:
    if path:
        return FileAudioSource(path)
    backend = settings.audio_backend
    if backend == "mock":
        return MockAudioSource()
    if backend == "sounddevice":
        return SoundDeviceSource(settings.sample_rate, settings.audio_device)
    if backend == "arecord" or (backend == "auto" and shutil.which("arecord")):
        return ARecordSource(settings.sample_rate, settings.audio_device)
    if backend == "auto":
        return SoundDeviceSource(settings.sample_rate, settings.audio_device)
    raise AudioError(f"Unsupported audio backend: {backend}")


def pcm_to_wav(pcm: bytes, sample_rate: int = 16000) -> bytes:
    """Wrap raw 16-bit mono PCM in a WAV container (in memory)."""
    import io
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(SAMPLE_WIDTH)
        output.setframerate(sample_rate)
        output.writeframes(pcm)
    return buffer.getvalue()


def iter_pcm_chunks(data: bytes, seconds: float, sample_rate: int) -> Iterator[bytes]:
    size = int(seconds * sample_rate) * SAMPLE_WIDTH
    for start in range(0, len(data), size):
        yield data[start:start + size]
