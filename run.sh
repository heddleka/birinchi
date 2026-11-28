#!/usr/bin/env bash
# Launch BIRINCHI. Extra arguments are passed to main.py: daemon, status, diagnose, startup…
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
if [ ! -x "$ROOT/.venv/bin/python" ]; then
  echo "Virtual environment missing. Run ./install.sh first." >&2
  exit 1
fi
export PYTHONUNBUFFERED=1
exec "$ROOT/.venv/bin/python" "$ROOT/main.py" "$@"
