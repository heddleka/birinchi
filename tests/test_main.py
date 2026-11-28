import json

import main


def test_version(capsys):
    assert main.main(["version"]) == 0
    assert "BIRINCHI 1.0.0" in capsys.readouterr().out


def test_status_command(tmp_path, capsys):
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"data_path": str(tmp_path / "data")}), encoding="utf-8")
    assert main.main(["status", "--config", str(config)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["wake_phrase"] == "hey birinchi"
    assert payload["tools"] > 20


def test_unknown_startup_action(tmp_path):
    config = tmp_path / "config.json"
    assert main.main(["startup", "bogus", "--config", str(config)]) == 2
