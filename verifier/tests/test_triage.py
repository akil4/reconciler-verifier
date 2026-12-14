from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest
from claim_verifier.triage import (
    ClaimRecord,
    classify_stated_source,
    detect_cross_claim_conflicts,
    load_claims,
    triage_claims,
    validate_as_of_date,
)


def test_validate_as_of_date_parses_iso_and_rejects_bad_dates() -> None:
    assert validate_as_of_date("2026-12-04") == dt.date(2026, 12, 4)
    with pytest.raises(ValueError):
        validate_as_of_date("04/12/2026")
    with pytest.raises(ValueError):
        validate_as_of_date("2026-02-30")


def test_classify_stated_source_flags_secondary_and_private_traps() -> None:
    press = classify_stated_source(
        "Reported in regional press coverage of the withdrawal.",
        (
            "Before notifying its withdrawal, the Hungarian government commissioned "
            "an internal legal assessment."
        ),
    )
    assert press.source_tier == "secondary_or_ngo"
    assert "secondary_source_trap" in press.risk_flags
    assert "anonymous_or_private_claim" in press.risk_flags

    ngo = classify_stated_source(
        "ICAN press release, July 2026.",
        "Tonga became the 100th state party to the Treaty on the Prohibition of Nuclear Weapons.",
    )
    assert ngo.source_tier == "secondary_or_ngo"
    assert "secondary_source_trap" in ngo.risk_flags
    assert ngo.target_authority == "UN Treaty Collection"

    anon = classify_stated_source(
        "Trade diplomats, speaking on condition of anonymity.",
        (
            "At the most recent closed-door session of the WTO General Council, "
            "delegations privately indicated..."
        ),
    )
    assert anon.source_tier == "unverifiable_or_anonymous"
    assert "anonymous_or_private_claim" in anon.risk_flags

    untc = classify_stated_source(
        "United Nations Treaty Collection, depositary status.",
        "The Arms Trade Treaty currently has 130 states parties.",
    )
    assert untc.source_tier == "primary_official"
    assert "temporal_snapshot" in untc.risk_flags
    assert "numeric_or_date_precision" in untc.risk_flags


def test_detect_cross_claim_conflicts_flags_wto_and_nato_tensions() -> None:
    claims = [
        ClaimRecord(
            claim_id="c-02",
            claim="The World Trade Organization currently has 164 members.",
            stated_source="WTO, 'Members and Observers'.",
            as_of="2026-12-04",
        ),
        ClaimRecord(
            claim_id="c-21",
            claim=(
                "Comoros became the World Trade Organization's 166th member "
                "when it acceded on 21 August 2024."
            ),
            stated_source="WTO, 'Members and Observers'.",
            as_of="2026-12-04",
        ),
        ClaimRecord(
            claim_id="c-03",
            claim=(
                "Sweden deposited its instrument of accession on 7 March 2024, "
                "becoming NATO's 32nd member."
            ),
            stated_source="NATO, 'Member countries'.",
            as_of="2026-12-04",
        ),
        ClaimRecord(
            claim_id="c-14",
            claim="Finland and Sweden both joined NATO in 2023.",
            stated_source="NATO, 'Member countries'.",
            as_of="2026-12-04",
        ),
    ]
    conflicts = detect_cross_claim_conflicts(claims)
    pairs = {(c[0], c[1]) for c in conflicts}
    assert ("c-02", "c-21") in pairs
    assert ("c-03", "c-14") in pairs


def test_load_claims_and_triage_claims_preserve_order(tmp_path: Path) -> None:
    claims_file = tmp_path / "claims.json"
    claims_file.write_text(
        json.dumps(
            [
                {
                    "claim_id": "c-01",
                    "claim": "The Paris Agreement entered into force on 4 November 2016.",
                    "stated_source": "United Nations Treaty Collection, depositary status.",
                    "as_of": "2026-12-04",
                }
            ]
        ),
        encoding="utf-8",
    )
    loaded = load_claims(claims_file)
    triaged = triage_claims(loaded)
    assert len(triaged) == 1
    assert triaged[0].claim.claim_id == "c-01"
    assert triaged[0].as_of_date == dt.date(2026, 12, 4)
