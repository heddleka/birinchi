#!/usr/bin/env bash
# Publish BIRINCHI to GitHub using the token already stored in git credentials.
# The token is never printed or written to a project file.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
OWNER="heddleka"
REPO="${1:-birinchi}"
REMOTE="https://github.com/${OWNER}/${REPO}.git"
PYTHON="${PYTHON:-.venv/bin/python}"
[ -x "$PYTHON" ] || PYTHON="python3"

echo "GitHub: ${OWNER}/${REPO}"

CREDS="$(printf 'protocol=https\nhost=github.com\n\n' | git credential fill 2>/dev/null || true)"
TOKEN="$(printf '%s\n' "$CREDS" | sed -n 's/^password=//p' | head -n 1)"
if [ -z "$TOKEN" ]; then
    echo "Xatolik: GitHub token topilmadi. Avval tokenni yangilang (docs/github.md)." >&2
    exit 1
fi

TMP_USER="$(mktemp)"
TMP_REPO="$(mktemp)"
trap 'rm -f "$TMP_USER" "$TMP_REPO"' EXIT

STATUS="$(curl -sS -o "$TMP_USER" -w '%{http_code}' \
    -H "Authorization: Bearer $TOKEN" -H 'Accept: application/vnd.github+json' \
    https://api.github.com/user)"
if [ "$STATUS" != "200" ]; then
    echo "Xatolik: token yaroqsiz (HTTP ${STATUS}). Yangi PAT yarating (docs/github.md)." >&2
    exit 1
fi
LOGIN="$("$PYTHON" -c 'import json,sys; print(json.load(open(sys.argv[1])).get("login",""))' "$TMP_USER")"
if [ "$LOGIN" != "$OWNER" ]; then
    echo "Xatolik: token ${LOGIN} akkauntiga tegishli, ${OWNER} kutilgan edi." >&2
    exit 1
fi

STATUS="$(curl -sS -o "$TMP_REPO" -w '%{http_code}' -X POST \
    -H "Authorization: Bearer $TOKEN" -H 'Accept: application/vnd.github+json' \
    -d "{\"name\":\"${REPO}\",\"private\":false,\"description\":\"Local-first personal AI voice assistant\"}" \
    https://api.github.com/user/repos)"
case "$STATUS" in
    201) echo "Repository yaratildi: https://github.com/${OWNER}/${REPO}" ;;
    422) echo "Repository allaqachon mavjud yoki nom band; davom etiladi." ;;
    *)   echo "Xatolik: repository yaratilmadi (HTTP ${STATUS})." >&2; head -c 500 "$TMP_REPO" >&2; exit 1 ;;
esac

if git remote get-url origin >/dev/null 2>&1; then
    git remote set-url origin "$REMOTE"
else
    git remote add origin "$REMOTE"
fi
BRANCH="$(git branch --show-current)"
git push -u origin "$BRANCH"
echo "Tayyor: ${REMOTE} (${BRANCH})"
