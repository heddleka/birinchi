import time

import pytest

from config import Settings
from core.bootstrap import create_context
from core.tooling import ToolResult
from voice.audio import AudioSource
from voice.pipeline import VoicePipeline
from voice.speech_to_text import FakeSpeechToText
from voice.text_to_speech import MockTextToSpeech
from voice.voice_activity import make_tone


class ScriptedSource(AudioSource):
    name = "scripted"

    def __init__(self, chunks):
        self.chunks = list(chunks)
        self.closed = False

    def open(self):
        pass

    def read(self, size):
        if not self.chunks:
            return b""
        data = self.chunks.pop(0)
        return data[:size] if len(data) > size else data

    def read_seconds(self, seconds, sample_rate):
        return self.read(max(1, int(seconds * sample_rate) * 2))

    def close(self):
        self.closed = True


class FakeBrain:
    def respond(self, text, context=None, language=""):
        return "Mock answer"

    def choose_tool(self, text, schemas):
        return None


@pytest.fixture
def ctx(tmp_path):
    settings = Settings(data_path=str(tmp_path), wake_chunk_seconds=0.02,
                        silence_timeout=0.1, barge_in=False, speak_responses=False,
                        conversation_timeout=5.0)
    context = create_context(settings)
    context.brain = FakeBrain()
    context.assistant.brain = FakeBrain()
    context.assistant.router.brain = None
    return context


def test_wake_to_command_cycle(ctx):
    calls = []
    ctx.registry._tools["set_volume"].handler = lambda level: (
        calls.append(level) or ToolResult.ok(f"Volume {level}%", {"volume": int(level)}))
    silence = b"\x00" * 1280
    source = ScriptedSource([
        make_tone(0.02, amplitude=12000),  # wake chunk
        make_tone(0.2, amplitude=12000),   # utterance
        silence, silence, silence, silence,
    ])
    stt = FakeSpeechToText(["hey birinchi", "set volume to 40"])
    tts = MockTextToSpeech()
    pipeline = VoicePipeline(ctx, source=source, stt=stt, tts=tts)
    events = []
    ctx.bus.subscribe("transcript", lambda event: events.append(event.payload["text"]))

    pipeline.start()
    deadline = time.monotonic() + 8
    while not calls and time.monotonic() < deadline:
        time.sleep(0.02)

    assert calls == ["40"]
    assert "set volume to 40" in events
    pipeline.stop()
    assert source.closed


def test_typed_command_speaks_response(ctx):
    ctx.settings.speak_responses = True
    tts = MockTextToSpeech()
    pipeline = VoicePipeline(ctx, source=ScriptedSource([]), tts=tts)
    response = pipeline.handle_text("tell me a story")
    assert response == "Mock answer"
    assert tts.spoken == ["Mock answer"]
    assert pipeline.status()["audio_backend"] == "scripted"


def test_start_and_stop(ctx):
    source = ScriptedSource([])
    pipeline = VoicePipeline(ctx, source=source, tts=MockTextToSpeech())
    pipeline.start()
    assert pipeline.running
    pipeline.stop()
    assert not pipeline.running
    assert source.closed
