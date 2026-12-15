# Offline setup guide

The entity reconciler runs offline on Linux with Python 3.11 or newer and no internet access.

## Prerequisites

* Linux `x86_64` with Python 3.11, 3.12, or 3.13 for native `rapidfuzz` wheels
* Pure-Python fallback included automatically if no native wheel matches the host Python or architecture

## Run with one command

Invoke `run.sh` from `reconciler/` or any other working directory with three positional paths:

```bash
./run.sh register_a.csv register_b.csv matches.csv
```

The script resolves paths relative to its own directory, pins BLAS and OpenMP thread environment variables to 1, sets `PYTHONUTF8=1`, uses an existing `rapidfuzz` installation or installs offline from `reconciler/wheels/`, and falls back to extracting a matching wheel or using `PurePythonFuzz` if `python3-venv` is unavailable.

## Manual offline installation

To pre-install dependencies without network access before running:

```bash
python3 -m venv .venv
.venv/bin/pip install --no-index --find-links=./wheels rapidfuzz
```

## Verify output format

Confirm that the generated `matches.csv` satisfies the headerless two-column schema:

```bash
PYTHONPATH=src python3 -m entity_reconciler.eval --matches matches.csv --format-only
```
