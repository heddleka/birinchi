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
    for attempt in range(5):
        offset = archive.stat().st_size if archive.exists() else 0
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        print(f"Downloading {URL} (resuming at {offset / 1_048_576:.0f} MiB) …")
        try:
            with requests.get(URL, stream=True, timeout=(30, 300), headers=headers) as response:
                response.raise_for_status()
                # A 206 response means the server honoured the resume request;
                # a 200 means we must start the file over.
                mode = "ab" if offset and response.status_code == 206 else "wb"
                with archive.open(mode) as handle:
                    for chunk in response.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            handle.write(chunk)
            break
        except requests.RequestException as exc:
            print(f"Download interrupted (attempt {attempt + 1}/5): {exc}")
    else:
        print("Download failed after 5 attempts. Re-run to resume.")
        return 1
    print("Extracting Ollama …")
    decompressor = zstandard.ZstdDecompressor()
    with archive.open("rb") as handle:
        data = decompressor.stream_reader(handle).read()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as tar:
        try:
            tar.extractall(destination, filter="data")  # Python 3.12+
        except TypeError:  # pragma: no cover - older interpreters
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
