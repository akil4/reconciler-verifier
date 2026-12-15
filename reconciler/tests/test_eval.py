from __future__ import annotations

import csv
from pathlib import Path

import pytest
from entity_reconciler.eval import (
    SampleKey,
    evaluate_matches,
    load_matches_csv,
    load_sample_key,
    summarize_cardinality,
    validate_matches_format,
)
from entity_reconciler.eval import (
    main as eval_main,
)

# Synthetic edge-case pairs reflecting format drift and distractor patterns from EDA.
SYNTHETIC_REGISTER_A = [
    {
        "record_id": "A000001",
        "name": "Mahenust  and Sons Infrastructure Private Limited",
        "jurisdiction": "IN",
        "city": "Jaipur",
        "address_line": "",
        "incorporated": "21 Jun 1956",
        "registry_ref": "",
    },
    {
        "record_id": "A000002",
        "name": "ORVUNA INTERNATIONAL CABLES KK",
        "jurisdiction": "JP",
        "city": "Fukuoka",
        "address_line": "",
        "incorporated": "08/06/1986",
        "registry_ref": "",
    },
    {
        "record_id": "A000003",
        "name": "galara foods pte ltd",
        "jurisdiction": "SG",
        "city": "SIN",
        "address_line": "",
        "incorporated": "1992-08-04",
        "registry_ref": "",
    },
    {
        "record_id": "A000004",
        "name": "Xanuna National Systems CO LTD",
        "jurisdiction": "JP",
        "city": "Yokohama",
        "address_line": "144 Export Promotion Zone, Yokohama",
        "incorporated": "-",
        "registry_ref": "A94957404",
    },
    {
        "record_id": "A000005",
        "name": "",
        "jurisdiction": "DE",
        "city": "Hamburg",
        "address_line": "",
        "incorporated": "N/A",
        "registry_ref": "",
    },
]

SYNTHETIC_REGISTER_B = [
    {
        "record_id": "B000010",
        "name": "Mahenust & Sons Infrastruucture Pvt Limited",
        "jurisdiction": "",
        "city": "Jaipur",
        "address_line": "260 Export Promotion Zone, Jaipur",
        "incorporated": "",
        "registry_ref": "",
    },
    {
        "record_id": "B000011",
        "name": "ORVUNA INTL. CABLES KK",
        "jurisdiction": "",
        "city": "Fukuoka",
        "address_line": "393 Compound, Fukuoka",
        "incorporated": "06/08/1986",
        "registry_ref": "B72669233",
    },
    {
        "record_id": "B000012",
        "name": "GALARA FOODS PTE LTD",
        "jurisdiction": "SG",
        "city": "",
        "address_line": "",
        "incorporated": "",
        "registry_ref": "B10057243",
    },
    {
        "record_id": "B000013",
        "name": "Galara Foods Pte. Ltd.",
        "jurisdiction": "SG",
        "city": "Singapore",
        "address_line": "",
        "incorporated": "1992",
        "registry_ref": "",
    },
    {
        "record_id": "B000014",
        "name": "Xanuna Group Systems Pte Limited",
        "jurisdiction": "SG",
        "city": "Singapore",
        "address_line": "329 Phase II, Singapore",
        "incorporated": "",
        "registry_ref": "",
    },
]


def _write_csv(path: Path, rows: list[list[str]]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerows(rows)
    return path


def test_load_sample_key_preserves_zero_match_and_multi_match_rows(tmp_path: Path) -> None:
    key_file = _write_csv(
        tmp_path / "sample_key.csv",
        [
            ["a_record_id", "b_record_id"],
            ["A000001", "B000010"],
            ["A000003", "B000012"],
            ["A000003", "B000013"],
            ["A000004", ""],
        ],
    )

    key = load_sample_key(key_file)
    assert key.sampled_a_ids == frozenset({"A000001", "A000003", "A000004"})
    assert key.true_pairs == frozenset(
        {
            ("A000001", "B000010"),
            ("A000003", "B000012"),
            ("A000003", "B000013"),
        }
    )


def test_evaluate_matches_ignores_unsampled_a_ids_and_penalizes_zero_match_fp() -> None:
    sample_key = SampleKey(
        sampled_a_ids=frozenset({"A000001", "A000003", "A000004"}),
        true_pairs=frozenset(
            {
                ("A000001", "B000010"),
                ("A000003", "B000012"),
                ("A000003", "B000013"),
            }
        ),
    )
    predicted = {
        ("A000001", "B000010"),  # TP
        ("A000003", "B000012"),  # TP (missed B000013 -> FN)
        ("A000004", "B000014"),  # FP on zero-match A record
        ("A999999", "B000011"),  # Unsampled A record: excluded from sample P/R/F1
    }

    metrics = evaluate_matches(predicted, sample_key)
    assert metrics.tp == 2
    assert metrics.fp == 1
    assert metrics.fn == 1
    assert metrics.precision == pytest.approx(2 / 3)
    assert metrics.recall == pytest.approx(2 / 3)
    assert metrics.f1 == pytest.approx(2 / 3)
    assert metrics.total_predicted == 4
    assert metrics.sampled_predicted == 3
    assert metrics.matched_a_total == 4
    assert metrics.matched_a_sample == 3


def test_evaluate_matches_handles_empty_predictions() -> None:
    sample_key = SampleKey(
        sampled_a_ids=frozenset({"A000001"}),
        true_pairs=frozenset({("A000001", "B000010")}),
    )
    metrics = evaluate_matches(set(), sample_key)
    assert metrics.tp == 0
    assert metrics.fp == 0
    assert metrics.fn == 1
    assert metrics.precision == 0.0
    assert metrics.recall == 0.0
    assert metrics.f1 == 0.0


def test_summarize_cardinality_counts_multi_matches() -> None:
    predicted = {
        ("A000001", "B000010"),
        ("A000003", "B000012"),
        ("A000003", "B000013"),
    }
    assert summarize_cardinality(predicted) == {1: 1, 2: 1}


def test_load_matches_csv_and_validate_format_accept_valid_file(tmp_path: Path) -> None:
    matches_file = _write_csv(
        tmp_path / "matches.csv",
        [
            ["A000001", "B000010"],
            ["A000003", "B000012"],
        ],
    )
    res = validate_matches_format(matches_file)
    assert res.ok is True
    assert res.unique_pairs == 2
    assert res.errors == ()
    assert load_matches_csv(matches_file) == {("A000001", "B000010"), ("A000003", "B000012")}


@pytest.mark.parametrize(
    ("rows", "expected_fragment"),
    [
        ([], "empty"),
        ([["a_record_id", "b_record_id"], ["A000001", "B000010"]], "header"),
        ([["A000001"]], "expected exactly 2"),
        ([["A0001", "B000010"]], "not an A-record id"),
        ([["A000001", "C000010"]], "not a B-record id"),
        ([["A000001", "B000010"], ["A000001", "B000010"]], "duplicate pair"),
    ],
)
def test_validate_matches_format_rejects_invalid_files(
    tmp_path: Path,
    rows: list[list[str]],
    expected_fragment: str,
) -> None:
    bad_file = _write_csv(tmp_path / "bad.csv", rows)
    res = validate_matches_format(bad_file)
    assert res.ok is False
    assert any(expected_fragment in err for err in res.errors)


def test_validate_matches_format_rejects_non_utf8_and_missing(tmp_path: Path) -> None:
    missing = validate_matches_format(tmp_path / "missing.csv")
    assert missing.ok is False
    assert "no such file" in missing.errors[0]

    bad_utf8 = tmp_path / "bad_utf8.csv"
    bad_utf8.write_bytes(b"\xff\xfeA000001,B000010\n")
    res = validate_matches_format(bad_utf8)
    assert res.ok is False
    assert "not valid UTF-8" in res.errors[0]


def test_synthetic_edge_case_fixture_matches_expected_schema() -> None:
    assert len(SYNTHETIC_REGISTER_A) == 5
    assert len(SYNTHETIC_REGISTER_B) == 5
    assert SYNTHETIC_REGISTER_A[4]["name"] == ""


def test_eval_cli_scores_valid_matches_and_rejects_bad_format(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    key_file = _write_csv(
        tmp_path / "sample_key.csv",
        [
            ["a_record_id", "b_record_id"],
            ["A000001", "B000010"],
            ["A000002", ""],
        ],
    )
    matches_file = _write_csv(
        tmp_path / "matches.csv",
        [["A000001", "B000010"]],
    )
    exit_code = eval_main(["--matches", str(matches_file), "--sample-key", str(key_file)])
    assert exit_code == 0
    out = capsys.readouterr().out
    assert "Precision=1.0000  Recall=1.0000  F1=1.0000" in out

    fmt_only_code = eval_main(["--matches", str(matches_file), "--format-only"])
    assert fmt_only_code == 0
    assert "Format OK: 1 unique pairs" in capsys.readouterr().out

    bad_file = _write_csv(tmp_path / "bad.csv", [["a_record_id", "b_record_id"]])
    bad_code = eval_main(["--matches", str(bad_file), "--sample-key", str(key_file)])
    assert bad_code == 1
