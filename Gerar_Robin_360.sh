#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
PY=tools/studio/.venv/bin/python
[[ -x "$PY" ]] || { echo 'Instale primeiro as dependências do Studio.' >&2; exit 1; }
exec "$PY" scripts/avis360/server360.py
