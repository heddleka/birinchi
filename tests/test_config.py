import json

import pytest

from config import Settings


def test_defaults_are_sane():
    settings = Settings()
    assert settings.wake_phrase == "hey birinchi"
    assert settings.default_response == "I'm listening, sir."
    assert settings.language in settings.supported_languages
    assert settings.store_audio is False
    assert settings.sample_rate == 16000


def test_load_missing_file_uses_defaults(tmp_path):
    settings = Settings.load(tmp_path / "missing.json")
    assert settings.model == Settings().model


def test_load_partial_config_keeps_defaults(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"wake_phrase": "ok computer", "unknown": 1}), encoding="utf-8")
    settings = Settings.load(path)
    assert settings.wake_phrase == "ok computer"
    assert settings.language == "uz"


def test_load_rejects_invalid_json(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError):
        Settings.load(path)


def test_environment_override(monkeypatch, tmp_path):
    monkeypatch.setenv("BIRINCHI_MODEL", "test-model")
    settings = Settings.load(tmp_path / "config.json")
    assert settings.model == "test-model"


def test_save_creates_file_and_roundtrips(tmp_path):
    path = tmp_path / "config.json"
    settings = Settings()
    settings.wake_phrase = "hey assistant"
    settings.save(path)
    reloaded = Settings.load(path)
    assert reloaded.wake_phrase == "hey assistant"
    assert json.loads(path.read_text(encoding="utf-8"))["wake_phrase"] == "hey assistant"


def test_update_validates_ranges():
    settings = Settings()
    settings.update({"mic_sensitivity": 100, "sample_rate": 10, "language": "xx", "bogus": True})
    assert settings.mic_sensitivity == 10.0
    assert settings.sample_rate == 8000
    assert settings.language == "en"
    assert not hasattr(settings, "bogus")
