from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlparse

from claim_verifier.brier import summarize_expected_score
from claim_verifier.validate import main as validate_cli
from claim_verifier.validate import validate_answers_format, validate_claims_check_payload

REPO_ROOT = Path(__file__).resolve().parents[2]
ANSWERS_PATH = REPO_ROOT / "verifier" / "answers.json"
CLAIMS_PATH = REPO_ROOT / "data" / "raw" / "problem_b" / "claims.json"
CLAIMS_CHECK_PATH = REPO_ROOT / "verifier" / "claims_check.json"

ALLOWED_OFFICIAL_HOSTS = frozenset(
    {
        "treaties.un.org",
        "documents.un.org",
        "www.un.org",
        "disarmament.unoda.org",
        "www.wto.org",
        "www.nato.int",
        "asp.icc-cpi.int",
        "www.icc-cpi.int",
        "unfccc.int",
    }
)


def test_answers_artifact_passes_schema_validation() -> None:
    """Validate committed answers.json schema, count, and optional claims matching."""
    claims_file = CLAIMS_PATH if CLAIMS_PATH.exists() else None
    result = validate_answers_format(ANSWERS_PATH, claims_file)
    assert result.ok is True, f"Validation failed: {result.errors}"
    assert result.answer_count == 30

    standalone = validate_answers_format(ANSWERS_PATH, None)
    assert standalone.ok is True, f"Standalone validation failed: {standalone.errors}"
    assert standalone.answer_count == 30


def test_answers_artifact_uses_primary_official_sources_and_clean_prose() -> None:
    """Ensure decisive verdicts cite verified official domains and clean prose."""
    entries = json.loads(ANSWERS_PATH.read_text(encoding="utf-8"))
    assert [entry["claim_id"] for entry in entries] == [f"c-{i:02d}" for i in range(1, 31)]

    for entry in entries:
        verdict = entry["verdict"]
        source = entry["primary_source"]
        reasoning = entry["reasoning"]

        if verdict in {"supported", "contradicted"}:
            parsed = urlparse(source)
            assert parsed.scheme == "https"
            assert parsed.netloc in ALLOWED_OFFICIAL_HOSTS
            assert "vertexaisearch" not in source
        else:
            assert source == ""

        assert not any(ch in reasoning for ch in ("\u2014", "\u2013", "\u201c", "\u201d", "(", ")"))


def test_claims_check_artifact_matches_answers_brier_expectations() -> None:
    """Verify claims_check.json schema, expected score calibration, and CLI handling."""
    payload = json.loads(CLAIMS_CHECK_PATH.read_text(encoding="utf-8"))
    errors = validate_claims_check_payload(payload, total_claims=30)
    assert errors == ()

    entries = json.loads(ANSWERS_PATH.read_text(encoding="utf-8"))
    summary = summarize_expected_score(entries)
    assert abs(float(payload["expected_correct"]) - summary.expected_correct) < 0.01
    assert abs(float(payload["expected_brier"]) - summary.expected_brier) < 1e-4

    methodology = str(payload["how_you_measured"])
    assert "\n" not in methodology
    assert not any(
        ch in methodology for ch in ("\u2014", "\u2013", "\u201c", "\u201d", "(", ")", ":")
    )

    exit_code = validate_cli(
        [
            "--answers",
            str(ANSWERS_PATH),
            "--claims-check",
            str(CLAIMS_CHECK_PATH),
        ]
    )
    assert exit_code == 0
