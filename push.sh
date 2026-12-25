#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

REMOTE_URL="https://github.com/harys-rifai/Ultimate-Ultron-avenger.git"

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "[!] Not a git repository. Initializing..."
  git init
fi

if ! git remote get-url origin >/dev/null 2>&1; then
  git remote add origin "$REMOTE_URL"
else
  git remote set-url origin "$REMOTE_URL"
fi

git branch -M main
git add -A
git commit -m "Push OpenUltron to Ultimate-Ultron-avenger" || true
git push -u origin main
