#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 3 ]; then
  echo "Usage: ./run.sh <register_a.csv> <register_b.csv> <matches.csv>" >&2
  exit 2
fi

REGISTER_A="$1"
REGISTER_B="$2"
MATCHES_OUT="$3"

PYTHON_BIN="${PYTHON_BIN:-python3}"
if [ -x ".venv/bin/python" ]; then
  PYTHON_BIN=".venv/bin/python"
fi

if ! "$PYTHON_BIN" -c "import rapidfuzz" >/dev/null 2>&1; then
  "$PYTHON_BIN" -m venv .venv
  PYTHON_BIN=".venv/bin/python"
  "$PYTHON_BIN" -m pip install --quiet --no-index --find-links=./wheels rapidfuzz
fi

PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}" \
  "$PYTHON_BIN" -m entity_reconciler.scorer "$REGISTER_A" "$REGISTER_B" "$MATCHES_OUT"
