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
    assert "TAYYOR" in window.status_pill.text()
    assert "kutmoqda" in window.state_label.text()
    assert "SOZLAMALAR" in window.settings_button.text()
    window.close()


def test_ui_language_switch(qt_app, tmp_path):
    from interface.window import MainWindow

    context = create_context(Settings(data_path=str(tmp_path), language="en", barge_in=False))
    pipeline = VoicePipeline(context, source=MockAudioSource([]), tts=MockTextToSpeech())
    window = MainWindow(context, pipeline)
    assert "Listening" in window.state_label.text()
    window.language = "uz"
    window.retranslate()
    assert "kutmoqda" in window.state_label.text()
    assert "YUBORISH" in window.send_button.text()
    window.close()


def test_translations_cover_all_languages():
    from interface.i18n import STRINGS, tr

    keys = set(STRINGS["en"])
    assert keys == set(STRINGS["uz"]) == set(STRINGS["ru"])
    for lang in STRINGS:
        for key in keys:
            assert tr(key, lang) not in {"", key}
    assert tr("missing_key", "uz") == "missing_key"
