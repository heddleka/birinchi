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

FILLED="$(printf 'protocol=https\nhost=github.com\n\n' | git credential fill 2>/dev/null || true)"
printf '%s\n' "$FILLED" | grep -q '^username=heddleka$' \
    || { echo "Saqlash muvaffaqiyatsiz: credential yozuvi topilmadi." >&2; exit 1; }

CHECK_TOKEN="$(printf '%s\n' "$FILLED" | sed -n 's/^password=//p' | head -n 1)"
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
STATUS="$(curl -sS -o "$TMP" -w '%{http_code}' \
    -H "Authorization: Bearer $CHECK_TOKEN" -H 'Accept: application/vnd.github+json' \
    https://api.github.com/user)"
unset CHECK_TOKEN
if [ "$STATUS" != "200" ]; then
    echo "Token saqlandi, lekin GitHub rad etdi (HTTP ${STATUS}). Yangi PAT kerak." >&2
    exit 1
fi
LOGIN="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("login",""))' "$TMP")"
if [ "$LOGIN" != "heddleka" ]; then
    echo "Xatolik: token ${LOGIN} ga tegishli, heddleka emas." >&2
    exit 1
fi
echo "Tasdiqlandi: ${LOGIN}. Token saqlandi (ekranga chiqmadi)."
echo "Keyin: ./scripts/publish_github.sh birinchi"
