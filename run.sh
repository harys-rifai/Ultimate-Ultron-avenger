#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -x ".venv/Scripts/python.exe" ]; then
  echo "[X] Ultron isn't installed in this folder yet: the .venv folder is missing."
  echo
  echo "  Install it with uv (https://docs.astral.sh/uv/), in this folder:"
  echo "    uv sync --extra desktop --extra voice --extra ultron-desktop --extra browser"
  echo "    cd frontend"
  echo "    npx -y npm@11.19.0 install"
  exit 1
fi

".venv/Scripts/python.exe" -m ultron.launcher "$@"
