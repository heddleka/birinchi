import pytest

from config import Settings
from core.bootstrap import create_context
from voice.audio import MockAudioSource
from voice.pipeline import VoicePipeline
from voice.text_to_speech import MockTextToSpeech


@pytest.fixture(scope="module")
def qt_app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_main_window_smoke(qt_app, tmp_path):
    from interface.window import MainWindow

    context = create_context(Settings(data_path=str(tmp_path), barge_in=False))
    pipeline = VoicePipeline(context, source=MockAudioSource([]), tts=MockTextToSpeech())
    window = MainWindow(context, pipeline)
    window.show()
    assert window.windowTitle().startswith("BIRINCHI")
    assert window.visualizer is not None
    assert "IDLE" in window.status_pill.text()
    window.close()
