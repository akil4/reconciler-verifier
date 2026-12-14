from __future__ import annotations

import csv
import os
import subprocess
import sys
from pathlib import Path

from entity_reconciler.eval import validate_matches_format

RECONCILER_DIR = Path(__file__).resolve().parents[1]


def _write_register(path: Path, rows: list[list[str]]) -> Path:
    header = [
        "record_id",
        "name",
        "jurisdiction",
        "city",
        "address_line",
        "incorporated",
        "registry_ref",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    return path


def test_packaging_artifacts_and_offline_wheels_exist() -> None:
    assert (RECONCILER_DIR / "run.sh").is_file()
    assert (RECONCILER_DIR / "SETUP.md").is_file()
    wheels = list((RECONCILER_DIR / "wheels").glob("rapidfuzz-*.whl"))
    assert len(wheels) >= 3


def test_scorer_cli_runs_end_to_end_and_passes_format_check(tmp_path: Path) -> None:
    reg_a = _write_register(
        tmp_path / "register_a.csv",
        [
            [
                "A000001",
                "Mahenust  and Sons Infrastructure Private Limited",
                "IN",
                "Jaipur",
                "",
                "21 Jun 1956",
                "",
            ],
            [
                "A000002",
                "Ulmavi Group Solutions SA",
                "FR",
                "Paris",
                "236 Industrial Estate, Paris",
                "",
                "",
            ],
        ],
    )
    reg_b = _write_register(
        tmp_path / "register_b.csv",
        [
            [
                "B020583",
                "Mahenust & Sons Infrastruucture Pvt Limited",
                "",
                "Jaipur",
                "260 Export Promotion Zone, Jaipur",
                "",
                "",
            ],
            [
                "B045815",
                "ULMAVI GROUP CASTINGS SARL",
                "FR",
                "Paris",
                "",
                "",
                "",
            ],
        ],
    )
    out_csv = tmp_path / "matches.csv"

    env = {**os.environ, "PYTHONPATH": str(RECONCILER_DIR / "src")}
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "entity_reconciler.scorer",
            str(reg_a),
            str(reg_b),
            str(out_csv),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    fmt = validate_matches_format(out_csv)
    assert fmt.ok is True
    assert out_csv.read_text(encoding="utf-8").strip() == "A000001,B020583"
