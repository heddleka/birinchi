#!/usr/bin/env bash
# Disable BIRINCHI startup and optionally remove local data / virtualenv.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"
if [ -x .venv/bin/python ]; then
  .venv/bin/python main.py startup disable || true
else
  echo "No virtual environment found; skipped startup disable."
fi

if [ "${1:-}" = "--purge-data" ]; then
  read -r -p "Type PURGE to permanently delete BIRINCHI conversation data: " answer
  if [ "$answer" = "PURGE" ]; then
    DATA="$(.venv/bin/python -c 'from config import Settings; print(Settings.load().resolved_data_path)')"
    echo "Deleting $DATA"
    rm -rf "$DATA"
  else
    echo "Data preserved."
  fi
fi

if [ "${1:-}" = "--remove-venv" ] || [ "${2:-}" = "--remove-venv" ]; then
  read -r -p "Delete the .venv directory? [y/N] " answer
  if [ "${answer,,}" = "y" ]; then
    rm -rf .venv
  fi
fi
echo "BIRINCHI startup disabled. Source code and configuration preserved."
