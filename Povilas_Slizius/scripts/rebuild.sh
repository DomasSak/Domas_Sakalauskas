#!/usr/bin/env bash
# Rebuild data/processed/ and results/ from data/oura/ with one command:  bash scripts/rebuild.sh
# (data/oura/ is made by reduce.py after a new download, which is a separate step)
set -euo pipefail
cd "$(dirname "$0")/.."
# Python: $PYTHON if set, else the active venv/conda "python", else python3, else python
# (on Windows python3 is often missing or opens the Microsoft Store).
if [ -n "${PYTHON:-}" ]; then
    PY="$PYTHON"
elif [ -n "${VIRTUAL_ENV:-}${CONDA_PREFIX:-}" ]; then
    PY=python
elif python3 -c "import sys" >/dev/null 2>&1; then
    PY=python3
else
    PY=python
fi
echo "Using $("$PY" --version 2>&1)"

"$PY" scripts/clean.py
"$PY" scripts/analyse.py
"$PY" scripts/model.py
"$PY" scripts/plots.py
"$PY" scripts/report.py
