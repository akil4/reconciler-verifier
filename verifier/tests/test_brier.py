from __future__ import annotations

import json
from pathlib import Path

import pytest
from claim_verifier.brier import (
    brier_score,
    expected_brier_if_calibrated,
    summarize_expected_score,
    verdict_probabilities,
)
from claim_verifier.validate import (
    main as verifier_main,
)
from claim_verifier.validate import (
    validate_answers_format,
    validate_claims_check_payload,
)


def test_verdict_probabilities_splits_remainder_equally() -> None:
    probs = verdict_probabilities("supported", 0.80)
    assert probs["supported"] == pytest.approx(0.80)
    assert probs["contradicted"] == pytest.approx(0.10)
    assert probs["unverifiable"] == pytest.approx(0.10)
    assert sum(probs.values()) == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("chosen", "confidence", "truth", "expected_brier"),
    [
        ("supported", 1.0, "supported", 0.000),
        ("supported", 0.9, "supported", 0.015),
        ("supported", 0.7, "supported", 0.135),
        ("supported", 0.5, "supported", 0.375),
        ("supported", 0.7, "contradicted", 1.235),
        ("supported", 0.9, "unverifiable", 1.715),
        ("supported", 1.0, "contradicted", 2.000),
    ],
)
def test_brier_score_matches_brief_reference_table(
    chosen: str,
    confidence: float,
    truth: str,
    expected_brier: float,
) -> None:
    assert brier_score(chosen, confidence, truth) == pytest.approx(expected_brier, abs=1e-9)


def test_expected_brier_calibration_scenarios_match_brief() -> None:
    # 70% accuracy scenario: 0.7 beats 0.9 and 0.34
    b_07 = 0.7 * brier_score("supported", 0.7, "supported") + 0.3 * brier_score(
        "supported", 0.7, "contradicted"
    )
    b_09 = 0.7 * brier_score("supported", 0.9, "supported") + 0.3 * brier_score(
        "supported", 0.9, "contradicted"
    )
    b_34 = 0.7 * brier_score("supported", 0.34, "supported") + 0.3 * brier_score(
        "supported", 0.34, "contradicted"
    )
    assert b_07 == pytest.approx(0.465, abs=1e-6)
    assert b_09 == pytest.approx(0.525, abs=1e-6)
    assert b_34 == pytest.approx(0.6594, abs=1e-4)

    # 50% accuracy scenario: 0.5 beats 0.34
    b_05_half = 0.5 * brier_score("supported", 0.5, "supported") + 0.5 * brier_score(
        "supported", 0.5, "contradicted"
    )
    b_34_half = 0.5 * brier_score("supported", 0.34, "supported") + 0.5 * brier_score(
        "supported", 0.34, "contradicted"
    )
    assert b_05_half == pytest.approx(0.625, abs=1e-6)
    assert b_34_half == pytest.approx(0.6634, abs=1e-4)
    assert expected_brier_if_calibrated(0.7) == pytest.approx(0.465, abs=1e-6)


def test_summarize_expected_score_computes_calibrated_totals() -> None:
    answers = [
        {
            "claim_id": "c-001",
            "verdict": "supported",
            "confidence": 0.9,
            "primary_source": "https://un.org/doc1",
            "reasoning": "Confirmed in resolution text.",
        },
        {
            "claim_id": "c-002",
            "verdict": "unverifiable",
            "confidence": 0.6,
            "primary_source": "",
            "reasoning": "No public record released.",
        },
    ]
    summary = summarize_expected_score(answers)
    assert summary.count == 2
    assert summary.expected_correct == pytest.approx(1.5)
    expected_avg = (expected_brier_if_calibrated(0.9) + expected_brier_if_calibrated(0.6)) / 2.0
    assert summary.expected_brier == pytest.approx(expected_avg)
    assert summary.verdict_counts == {"supported": 1, "unverifiable": 1}


def test_validate_answers_format_accepts_valid_and_rejects_bad_entries(tmp_path: Path) -> None:
    claims = [
        {"claim_id": "c-001", "claim": "A", "stated_source": "S1", "as_of": "2026-01-01"},
        {"claim_id": "c-002", "claim": "B", "stated_source": "S2", "as_of": "2026-01-01"},
    ]
    valid_answers = [
        {
            "claim_id": "c-001",
            "verdict": "supported",
            "confidence": 0.92,
            "primary_source": "https://example.gov/doc",
            "reasoning": "Clause 4 states X.",
        },
        {
            "claim_id": "c-002",
            "verdict": "unverifiable",
            "confidence": 0.55,
            "primary_source": "",
            "reasoning": "Record is not public.",
        },
    ]
    claims_path = tmp_path / "claims.json"
    answers_path = tmp_path / "answers.json"
    claims_path.write_text(json.dumps(claims), encoding="utf-8")
    answers_path.write_text(json.dumps(valid_answers), encoding="utf-8")

    ok_res = validate_answers_format(answers_path, claims_path)
    assert ok_res.ok is True
    assert ok_res.answer_count == 2

    bad_answers = [
        {
            "claim_id": "c-001",
            "verdict": "supported",
            "confidence": True,
            "primary_source": "",
            "reasoning": "   ",
        },
        {
            "claim_id": "c-001",
            "verdict": "unknown",
            "confidence": 0.20,
            "primary_source": "x",
            "reasoning": "y",
        },
    ]
    bad_path = tmp_path / "bad_answers.json"
    bad_path.write_text(json.dumps(bad_answers), encoding="utf-8")
    bad_res = validate_answers_format(bad_path, claims_path)
    assert bad_res.ok is False
    assert any("missing an answer for c-002" in e for e in bad_res.errors)
    assert any("more than once" in e for e in bad_res.errors)
    assert any("confidence must be a number" in e for e in bad_res.errors)
    assert any("primary_source is empty" in e for e in bad_res.errors)
    assert any("outside 0.34 to 1.0" in e for e in bad_res.errors)


def test_validate_claims_check_payload_checks_fields_and_bounds() -> None:
    good = {
        "expected_correct": 24,
        "expected_brier": 0.28,
        "how_you_measured": "Summed calibrated confidence probabilities across all 30 claims.",
    }
    assert validate_claims_check_payload(good, total_claims=30) == ()

    bad = {"expected_correct": 35, "expected_brier": 2.5}
    errors = validate_claims_check_payload(bad, total_claims=30)
    assert len(errors) == 3


def test_validate_cli_prints_expected_brier_summary(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    claims_path = tmp_path / "claims.json"
    answers_path = tmp_path / "answers.json"
    claims_path.write_text(
        json.dumps(
            [{"claim_id": "c-001", "claim": "X", "stated_source": "S", "as_of": "2026-01-01"}]
        ),
        encoding="utf-8",
    )
    answers_path.write_text(
        json.dumps(
            [
                {
                    "claim_id": "c-001",
                    "verdict": "supported",
                    "confidence": 0.7,
                    "primary_source": "https://example.org/doc",
                    "reasoning": "Confirmed by section 2.",
                }
            ]
        ),
        encoding="utf-8",
    )
    rc = verifier_main(["--answers", str(answers_path), "--claims", str(claims_path)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Format OK: 1 answers" in out
    assert "Expected Brier=0.4650" in out
