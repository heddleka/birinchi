"""Background voice session manager: wake word, conversation and speech output."""

from __future__ import annotations

import threading
import time

from config import Settings
from core import assistant as assistant_states
from core.assistant import Assistant
from core.bootstrap import AppContext
from core.events import EventBus

from .audio import AudioError, AudioSource, create_audio_source
from .speech_to_text import SpeechToText
from .text_to_speech import TextToSpeech
from .voice_activity import VoiceActivityDetector
from .wake_word import WakeDetector


class VoicePipeline:
    def __init__(self, context: AppContext, source: AudioSource | None = None,
                 stt: SpeechToText | None = None, tts=None,
                 wake: WakeDetector | None = None) -> None:
        self.context = context
        self.settings: Settings = context.settings
        self.bus: EventBus = context.bus
        self.assistant: Assistant = context.assistant
        self.source = source or create_audio_source(self.settings)
        self.stt = stt or SpeechToText(self.settings)
        self.tts = tts or TextToSpeech(self.settings)
        self.vad = VoiceActivityDetector(
            self.settings.sample_rate, self.settings.mic_sensitivity,
            self.settings.silence_timeout, self.settings.max_utterance_seconds,
        )
        self.wake = wake or WakeDetector(self.settings, self.stt, self.vad)
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self._wake_thread: threading.Thread | None = None
        self._interrupted = False

    @property
    def running(self) -> bool:
        return any(thread.is_alive() for thread in self._threads)

    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        self._wake_thread = threading.Thread(target=self._wake_loop, name="birinchi-wake", daemon=True)
        self._threads = [self._wake_thread]
        self._wake_thread.start()
        self.bus.publish("pipeline", running=True)

    def stop(self) -> None:
        self._stop.set()
        self.tts.stop()
        current = threading.current_thread()
        for thread in self._threads:
            if thread.is_alive() and thread is not current:
                thread.join(timeout=2.0)
        try:
            self.source.close()
        except Exception:
            pass
        self._threads = []
        self.bus.publish("pipeline", running=False)

    # ------------------------------------------------------------------- wake
    def _wake_loop(self) -> None:
        while not self._stop.is_set():
            if self.assistant.paused:
                self._stop.wait(0.25)
                continue
            try:
                detected = self.wake.listen(self.source, self._stop,
                                            lambda transcript: self.assistant.wake(transcript))
            except AudioError as exc:
                self.bus.publish("error", message=f"Microphone unavailable: {exc}")
                self._stop.wait(1.0)
                continue
            except Exception as exc:
                self.bus.publish("error", message=f"Wake listener error: {exc}")
                self._stop.wait(0.5)
                continue
            if detected and not self._stop.is_set():
                self._conversation_loop()

    # ----------------------------------------------------------- conversation
    def _conversation_loop(self) -> None:
        if self.settings.speak_responses:
            self._speak(self.settings.default_response)
        deadline = time.monotonic() + self.settings.conversation_timeout
        while not self._stop.is_set() and not self.assistant.paused:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            utterance = next(self.vad.iter_utterances(
                self.source, self._stop, idle_timeout=remaining), None)
            if not utterance or self._stop.is_set():
                break
            if time.monotonic() > deadline:
                break
            try:
                transcript = self.stt.transcribe(utterance,
                                                 language=self.settings.language or None).text
            except Exception as exc:
                self.bus.publish("error", message=f"Speech recognition failed: {exc}")
                continue
            if not transcript.strip():
                continue
            response = self.assistant.handle_text(transcript, source="voice")
            if self.assistant.state == assistant_states.SHUTDOWN:
                self.stop()
                return
            if self.assistant.paused:
                break
            if self.settings.speak_responses:
                self._speak(response)
            if self.assistant.active:
                deadline = time.monotonic() + self.settings.conversation_timeout
        self.bus.publish("conversation_end", reason="timeout")

    # ------------------------------------------------------------------- audio
    def _speak(self, text: str) -> bool:
        if not text:
            return False
        self.assistant.set_state(assistant_states.SPEAKING)
        self.bus.publish("speaking", text=text)
        stop_event = threading.Event()
        monitor: threading.Thread | None = None
        if self.settings.barge_in:
            monitor = threading.Thread(target=self._monitor_interruption,
                                       args=(stop_event,), name="birinchi-barge-in", daemon=True)
            monitor.start()
        try:
            return self.tts.speak(text, self.router_language(text), stop_event=stop_event)
        finally:
            stop_event.set()
            if monitor is not None and monitor.is_alive():
                monitor.join(timeout=0.5)
            if self.assistant.state == assistant_states.SPEAKING:
                self.assistant.set_state(assistant_states.IDLE)

    def router_language(self, text: str) -> str:
        return self.assistant.router.language(text)

    def _monitor_interruption(self, stop_event: threading.Event) -> None:
        """Listen on a second input stream so the user can interrupt speech."""
        try:
            monitor_source = create_audio_source(self.settings)
            monitor_source.open()
        except Exception:
            return
        grace = time.monotonic() + 0.4
        try:
            while not stop_event.is_set() and not self._stop.is_set():
                chunk = monitor_source.read_seconds(0.06, self.settings.sample_rate)
                if not chunk:
                    break
                if time.monotonic() < grace:
                    continue
                if self.vad.contains_speech(chunk, min_ratio=0.25):
                    self._interrupted = True
                    stop_event.set()
                    self.tts.stop()
                    self.bus.publish("interrupted", by="voice")
                    break
        except Exception:
            pass
        finally:
            monitor_source.close()

    # ------------------------------------------------------------ UI commands
    def trigger_wake(self) -> None:
        """Software wake button for the UI / keyboard shortcut."""
        self.assistant.wake("ui-button")
        self.bus.publish("wake", transcript="ui-button")

    def handle_text(self, text: str) -> str:
        """Type a command in the UI and hear the response."""
        response = self.assistant.handle_text(text, source="ui")
        if self.settings.speak_responses and response:
            self._speak(response)
        return response

    def status(self) -> dict[str, object]:
        return {
            "running": self.running,
            "audio_backend": getattr(self.source, "name", "unknown"),
            "wake_phrase": self.settings.wake_phrase,
            "wake_model": self.settings.wake_model,
            "stt_model": self.settings.stt_model,
            "interrupted": self._interrupted,
            "tts": self.tts.capabilities(),
        }
