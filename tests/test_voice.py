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
