#!/usr/bin/env python3
"""Create a default configuration only when none exists (never overwrite)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import Settings  # noqa: E402


def main() -> int:
    settings = Settings.load()
    path = settings.config_path
    if path.exists():
        print(f"Configuration preserved: {path}")
        return 0
    settings.save()
    print(f"Created default configuration: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
