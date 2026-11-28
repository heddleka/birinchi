import threading
import wave
import io

from config import Settings
from voice.audio import MockAudioSource, bytes_to_samples, pcm_to_wav
from voice.speech_to_text import FakeSpeechToText
from voice.text_to_speech import MockTextToSpeech
from voice.voice_activity import VoiceActivityDetector, make_tone, rms_dbfs
from voice.wake_word import WakeDetector


def silence(seconds, sample_rate=16000):
    return b"\x00" * int(seconds * sample_rate) * 2


def test_wake_phrase_variants():
    settings = Settings(wake_similarity=0.72)
    detector = WakeDetector(settings, FakeSpeechToText())
    assert detector.matches("Hey Birinchi, open firefox")
    assert detector.matches("hi birinchy")
    assert detector.matches("Хей биринчи")
    # Real tiny int8 STT output frequently splits the name like this.
    assert detector.matches("The low ser, Buren Chee is ready")
    assert detector.matches("hey biren chee")
    assert detector.matches("birinchi, open firefox")
    assert not detector.matches("please open the browser")
    assert not detector.matches("")


def test_configurable_wake_phrase():
    detector = Settings(wake_phrase="ok computer")
    wake = WakeDetector(detector, FakeSpeechToText())
    assert wake.matches("OK Computer, please help")
    assert not wake.matches("hey birinchi")


def test_wake_listen_uses_tiny_model_and_callback():
    settings = Settings(wake_chunk_seconds=0.02)
    stt = FakeSpeechToText(["random noise", "hey birinchi"])
    wake = WakeDetector(settings, stt)
    detected = []
    source = MockAudioSource([make_tone(0.02, amplitude=12000), make_tone(0.02, amplitude=12000)])
    found = wake.listen(source, threading.Event(), detected.append)
    assert found and detected == ["hey birinchi"]
    assert all(call[2] == settings.wake_model for call in stt.calls)


def test_wake_listen_stops_on_event():
    wake = WakeDetector(Settings(wake_chunk_seconds=0.02), FakeSpeechToText([]))
    event = threading.Event()
    event.set()
    assert not wake.listen(MockAudioSource(), event, lambda text: None)


def test_vad_detects_tone_and_ignores_silence():
    vad = VoiceActivityDetector(sensitivity=1.0)
    assert vad.is_speech(make_tone(0.02, amplitude=12000))
    assert not vad.is_speech(silence(0.02))
    assert rms_dbfs(silence(0.02)) < -90


def test_vad_iterates_one_utterance():
    vad = VoiceActivityDetector(silence_timeout=0.1, max_seconds=2.0)
    source = MockAudioSource([make_tone(0.2, amplitude=12000)] + [silence(0.12)] * 6,
                             silence=False)
    utterances = list(vad.iter_utterances(source))
    assert utterances and len(utterances[0]) > 1000


def test_pcm_to_wav_roundtrip():
    pcm = make_tone(0.05)
    wav = pcm_to_wav(pcm)
    with wave.open(io.BytesIO(wav), "rb") as handle:
        assert handle.getframerate() == 16000
        assert handle.getnchannels() == 1
        assert bytes_to_samples(handle.readframes(40)) == bytes_to_samples(pcm[:80])


def test_mock_tts():
    tts = MockTextToSpeech()
    assert tts.speak("hello", "en")
    assert tts.spoken == ["hello"]


def test_voice_download_writes_model_and_config(tmp_path, monkeypatch):
    import voice.text_to_speech as tts_module

    class FakeResponse:
        def __init__(self, chunks):
            self.chunks = chunks

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def raise_for_status(self):
            pass

        def iter_content(self, chunk_size):
            yield from self.chunks

    urls = []

    def fake_get(url, **kwargs):
        urls.append(url)
        payload = [b"x" * 2000] if url.endswith(".onnx") else [b'{"sample_rate": 22050}']
        return FakeResponse(payload)

    monkeypatch.setattr(tts_module.requests, "get", fake_get)
    result = tts_module.TextToSpeech._download_voice(
        "test-voice", "https://example.test/model.onnx", tmp_path
    )
    assert result == tmp_path / "test-voice.onnx"
    assert result.stat().st_size == 2000
    assert (tmp_path / "test-voice.onnx.json").exists()
    assert len(urls) == 2


def test_voice_download_retries_after_network_error(tmp_path, monkeypatch):
    import requests

    import voice.text_to_speech as tts_module

    attempts = []

    def flaky_get(url, **kwargs):
        attempts.append(url)
        if len(attempts) == 1:
            raise requests.ConnectionError("temporary outage")
        payload = [b"x" * 2000] if url.endswith(".onnx") else [b'{"sample_rate": 22050}']

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def raise_for_status(self):
                pass

            def iter_content(self, chunk_size):
                yield from payload

        return Response()

    monkeypatch.setattr(tts_module.requests, "get", flaky_get)
    result = tts_module.TextToSpeech._download_voice(
        "retry-voice", "https://example.test/model.onnx", tmp_path
    )
    assert result is not None and result.exists()
    assert len(attempts) == 3
