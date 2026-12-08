from __future__ import annotations

import csv
from pathlib import Path

from entity_reconciler.baseline import (
    basic_normalize_name,
    reconcile_exact_baseline,
    run_baseline_cli,
    write_matches_csv,
)
from entity_reconciler.eval import validate_matches_format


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


def test_basic_normalize_name_lowercases_and_collapses_whitespace() -> None:
    assert basic_normalize_name("  GALARA   FOODS PTE LTD  ") == "galara foods pte ltd"
    assert basic_normalize_name("") == ""
    assert basic_normalize_name("   ") == ""


def test_reconcile_exact_baseline_matches_lowercased_names_and_skips_blanks() -> None:
    reg_a = [
        {"record_id": "A000001", "name": "galara foods pte ltd"},
        {"record_id": "A000002", "name": "Mahenust  and Sons Infrastructure Private Limited"},
        {"record_id": "A000003", "name": ""},
    ]
    reg_b = [
        {"record_id": "B000010", "name": "GALARA FOODS PTE LTD"},
        {"record_id": "B000011", "name": "Galara Foods Pte. Ltd."},
        {"record_id": "B000012", "name": "Mahenust & Sons Infrastruucture Pvt Limited"},
        {"record_id": "B000013", "name": "   "},
    ]

    pairs = reconcile_exact_baseline(reg_a, reg_b)
    assert pairs == {("A000001", "B000010")}


def test_write_matches_csv_and_baseline_cli_produce_valid_headerless_output(tmp_path: Path) -> None:
    reg_a_path = _write_register(
        tmp_path / "register_a.csv",
        [
            ["A000001", "Rudhorn Fisheries Limited", "GB", "Edinburgh", "", "1999-06-21", ""],
            ["A000002", "Unknown Corp", "US", "", "", "", ""],
        ],
    )
    reg_b_path = _write_register(
        tmp_path / "register_b.csv",
        [
            ["B000010", "RUDHORN FISHERIES LIMITED", "GB", "Edinburgh", "", "", ""],
            ["B000011", "Other Co", "DE", "", "", "", ""],
        ],
    )
    out_path = tmp_path / "matches.csv"

    write_matches_csv({("A000001", "B000010")}, out_path)
    assert validate_matches_format(out_path).ok is True

    cli_out = tmp_path / "cli_matches.csv"
    rc = run_baseline_cli([str(reg_a_path), str(reg_b_path), str(cli_out)])
    assert rc == 0
    assert validate_matches_format(cli_out).ok is True
    assert cli_out.read_text(encoding="utf-8").strip() == "A000001,B000010"
