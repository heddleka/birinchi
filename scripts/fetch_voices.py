#!/usr/bin/env python3
"""Download Piper voice models into the local data directory (offline thereafter)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import Settings  # noqa: E402
from voice.text_to_speech import TextToSpeech, VOICE_CATALOG  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--languages", nargs="*", default=["en", "ru"])
    parser.add_argument("--voice", help="Download one named voice from the catalog")
    args = parser.parse_args()
    settings = Settings.load()
    tts = TextToSpeech(settings)
    keys = [args.voice] if args.voice else [
        {"en": "en_US-amy-low", "ru": "ru_RU-irina-medium", "uz": "ru_RU-irina-medium"}[lang]
        for lang in args.languages if lang in {"en", "ru", "uz"}
    ]
    for key in keys:
        if key not in VOICE_CATALOG:
            print(f"Unknown voice: {key}")
            continue
        path = tts._download_voice(key, VOICE_CATALOG[key], Path(settings.voice_cache_path))
        print(f"{key}: {'ready at ' + str(path) if path else 'download failed'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
