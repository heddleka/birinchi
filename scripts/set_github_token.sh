#!/usr/bin/env bash
# Store a GitHub token in the local git credential store without echoing it.
set -euo pipefail

read -rs -p 'GitHub PAT (classic, repo huquqi): ' TOKEN
echo
if [ -z "${TOKEN:-}" ]; then
    echo "Token kiritilmadi." >&2
    exit 1
fi

printf 'protocol=https\nhost=github.com\nusername=heddleka\npassword=%s\n\n' "$TOKEN" \
    | git credential approve
unset TOKEN

printf 'protocol=https\nhost=github.com\n\n' | git credential fill 2>/dev/null \
    | grep -q '^username=heddleka$' || { echo "Saqlash muvaffaqiyatsiz." >&2; exit 1; }
echo "Token saqlandi (maxfiy ko‘rinmaydi)."
echo "Keyin: ./scripts/publish_github.sh birinchi"
