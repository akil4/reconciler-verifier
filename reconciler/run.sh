#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 3 ]; then
  echo "Usage: ./run.sh <register_a.csv> <register_b.csv> <matches.csv>" >&2
  exit 2
fi

REGISTER_A="$1"
REGISTER_B="$2"
MATCHES_OUT="$3"

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

export PYTHONUTF8=1
export LC_ALL="${LC_ALL:-C.UTF-8}"
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1

PYTHON_BIN="${PYTHON_BIN:-python3}"
if [ -x "$SCRIPT_DIR/.venv/bin/python" ]; then
  PYTHON_BIN="$SCRIPT_DIR/.venv/bin/python"
fi

WHEEL_SITE=""
cleanup() {
  if [ -n "$WHEEL_SITE" ] && [ -d "$WHEEL_SITE" ]; then
    rm -rf "$WHEEL_SITE"
  fi
}
trap cleanup EXIT

if ! "$PYTHON_BIN" -c "import rapidfuzz" >/dev/null 2>&1; then
  if "$PYTHON_BIN" -m venv "$SCRIPT_DIR/.venv" >/dev/null 2>&1; then
    if "$SCRIPT_DIR/.venv/bin/python" -m pip install --quiet --no-index \
      --find-links="$SCRIPT_DIR/wheels" rapidfuzz >/dev/null 2>&1; then
      PYTHON_BIN="$SCRIPT_DIR/.venv/bin/python"
    fi
  fi
fi

if ! "$PYTHON_BIN" -c "import rapidfuzz" >/dev/null 2>&1; then
  ARCH="$(uname -m)"
  PY_TAG="$("$PYTHON_BIN" -c 'import sys; print(f"cp{sys.version_info[0]}{sys.version_info[1]}")')"
  if [ "$ARCH" = "x86_64" ]; then
    WHEEL_MATCH="$(ls "$SCRIPT_DIR"/wheels/rapidfuzz-*-"${PY_TAG}"-*"x86_64.whl" 2>/dev/null | head -n 1 || true)"
    if [ -n "$WHEEL_MATCH" ]; then
      WHEEL_SITE="$(mktemp -d)"
      "$PYTHON_BIN" -m zipfile -e "$WHEEL_MATCH" "$WHEEL_SITE"
    fi
  fi
fi

PYTHONPATH="$SCRIPT_DIR/src${WHEEL_SITE:+:$WHEEL_SITE}${PYTHONPATH:+:$PYTHONPATH}" \
  "$PYTHON_BIN" -m entity_reconciler.scorer "$REGISTER_A" "$REGISTER_B" "$MATCHES_OUT"
