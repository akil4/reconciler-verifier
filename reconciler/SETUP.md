# Offline setup guide

The Problem A reconciler runs offline on Linux with Python 3.11 or newer and no internet access.

## Prerequisites

* Linux `x86_64` with Python 3.11, 3.12, or 3.13
* Bundled `rapidfuzz` wheels inside `reconciler/wheels/`

## Run with one command

From the `reconciler/` directory, invoke `run.sh` with the input registers and destination path:

```bash
chmod +x run.sh
./run.sh register_a.csv register_b.csv matches.csv
```

If `rapidfuzz` is not already available to `python3`, `run.sh` creates `.venv`, installs `rapidfuzz` offline from `./wheels`, and executes `entity_reconciler.scorer`.

## Manual offline installation

To pre-install dependencies without network access before running:

```bash
python3 -m venv .venv
.venv/bin/pip install --no-index --find-links=./wheels rapidfuzz
```

## Verify output format

Confirm that the generated `matches.csv` satisfies the headerless two-column schema:

```bash
python3 check_format.py matches.csv
```
