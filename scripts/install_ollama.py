#!/usr/bin/env python3
"""Install Ollama into the user's home directory (no sudo, no system changes)."""

from __future__ import annotations

import io
import os
import stat
import sys
import tarfile
from pathlib import Path

import requests
import zstandard

RELEASE = "v0.40.19"
URL = f"https://github.com/ollama/ollama/releases/download/{RELEASE}/ollama-linux-amd64.tar.zst"


def main() -> int:
    destination = Path.home() / ".local" / "opt" / "ollama"
    destination.mkdir(parents=True, exist_ok=True)
    archive = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "ollama-linux-amd64.tar.zst"
    archive.parent.mkdir(parents=True, exist_ok=True)
    if not archive.exists():
        print(f"Downloading {URL} …")
        with requests.get(URL, stream=True, timeout=180) as response:
            response.raise_for_status()
            with archive.open("wb") as handle:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    handle.write(chunk)
    print("Extracting Ollama …")
    decompressor = zstandard.ZstdDecompressor()
    with archive.open("rb") as handle:
        data = decompressor.stream_reader(handle).read()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as tar:
        tar.extractall(destination)
    binary = destination / "bin" / "ollama"
    binary.chmod(binary.stat().st_mode | stat.S_IXUSR)
    link = Path.home() / ".local" / "bin" / "ollama"
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.exists() or link.is_symlink():
        link.unlink()
    link.symlink_to(binary)
    print(f"Ollama installed: {binary}")
    print(f"Symlink: {link}  (add ~/.local/bin to PATH)")
    print("Next: ollama serve &  then  ollama pull qwen2.5:3b-instruct")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
