#!/usr/bin/env bash
# BIRINCHI installation — user-local, non-destructive.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"
echo "== BIRINCHI installation =="

if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)' 2>/dev/null; then
  echo "Python 3.11+ is required. BIRINCHI will bootstrap Python 3.12 with uv."
fi

if ! command -v uv >/dev/null 2>&1; then
  echo "Installing uv (user-local package manager)…"
  UV_INSTALL_DIR="$HOME/.local/bin" sh -c "$(curl -fsSL https://astral.sh/uv/install.sh)"
fi
export PATH="$HOME/.local/bin:$PATH"

if [ ! -x .venv/bin/python ]; then
  echo "Creating virtual environment with Python 3.12…"
  uv venv .venv --python 3.12
fi

echo "Installing Python dependencies…"
uv pip install --python .venv/bin/python -r requirements.txt

echo "Initializing configuration (existing settings are preserved)…"
.venv/bin/python scripts/init_config.py

echo "Downloading offline speech voices…"
.venv/bin/python scripts/fetch_voices.py --languages en ru || echo "Voice download failed; spd-say fallback will be used."

if command -v ollama >/dev/null 2>&1; then
  echo "Ollama found: $(command -v ollama)"
else
  echo "Ollama not found in PATH. It is required for AI reasoning."
  echo "  - Ubuntu with sudo: curl -fsSL https://ollama.com/install.sh | sh"
  echo "  - No sudo:          .venv/bin/python scripts/install_ollama.py"
  if [ "${BIRINCHI_INSTALL_OLLAMA:-0}" = "1" ]; then
    export PATH="$HOME/.local/bin:$PATH"
    .venv/bin/python scripts/install_ollama.py
  fi
fi

if command -v ollama >/dev/null 2>&1; then
  echo "To download the assistant model, run:"
  echo "  ollama serve &"
  echo "  ollama pull qwen2.5:3b-instruct"
  if [ "${BIRINCHI_PULL_MODEL:-0}" = "1" ]; then
    echo "Pulling model (this may take several minutes)…"
    ollama pull qwen2.5:3b-instruct || echo "Model download failed; run it manually later."
  fi
fi

if [ "${BIRINCHI_ENABLE_STARTUP:-0}" = "1" ]; then
  echo "Enabling background startup…"
  .venv/bin/python main.py startup enable
fi

echo "Running diagnostics…"
.venv/bin/python main.py diagnose || true
echo "Installation complete. Launch with: ./run.sh"
