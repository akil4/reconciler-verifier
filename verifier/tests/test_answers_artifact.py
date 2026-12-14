from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlparse

from claim_verifier.validate import validate_answers_format

REPO_ROOT = Path(__file__).resolve().parents[2]
ANSWERS_PATH = REPO_ROOT / "verifier" / "answers.json"
CLAIMS_PATH = REPO_ROOT / "data" / "raw" / "problem_b" / "claims.json"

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
