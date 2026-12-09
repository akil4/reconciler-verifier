from __future__ import annotations

from entity_reconciler.blocking import CandidateBlocker
from entity_reconciler.matcher import reconcile_rapidfuzz


def test_blocker_exposes_integer_indexed_b_arrays() -> None:
    reg_b = [
        {"record_id": "B000010", "name": "Yoryer Granite Inc.", "jurisdiction": "US"},
        {"record_id": "B000011", "name": "Other Corp Ltd", "jurisdiction": "GB"},
    ]
    blocker = CandidateBlocker.build(reg_b)

    indices = blocker.candidate_indices_for(
        {"record_id": "A000001", "name": "YORRYER GRANITE INC", "jurisdiction": "US"}
    )
    assert len(indices) == 1
    idx = next(iter(indices))
    assert blocker.b_ids[idx] == "B000010"
    assert blocker.b_norm_names[idx] == "yoryer granite"


def test_reconcile_rapidfuzz_matches_typos_and_rejects_non_matches() -> None:
    reg_a = [
        {"record_id": "A000001", "name": "YORRYER GRANITE INC", "jurisdiction": "US"},
        {"record_id": "A000002", "name": "Falavi NationalF inance GmbH", "jurisdiction": "DE"},
        {
            "record_id": "A000003",
            "name": "Kalyan International Pigments Ltda",
            "jurisdiction": "BR",
        },
        {"record_id": "A000004", "name": "", "jurisdiction": "US"},
    ]
    reg_b = [
        {"record_id": "B000010", "name": "Yoryer Granite Inc.", "jurisdiction": "US"},
        {"record_id": "B000011", "name": "Falavi National Finance gmbh", "jurisdiction": "DE"},
        {
            "record_id": "B000012",
            "name": "Kalyan Internaitonal Pigments Ltda.",
            "jurisdiction": "BR",
        },
        {"record_id": "B000013", "name": "Kalyan Overseas Ceramics Ltda", "jurisdiction": "BR"},
    ]

    pairs = reconcile_rapidfuzz(reg_a, reg_b, threshold=0.85)
    assert ("A000001", "B000010") in pairs
    assert ("A000002", "B000011") in pairs
    assert ("A000003", "B000012") in pairs
    assert ("A000003", "B000013") not in pairs
    assert all(a != "A000004" for a, _ in pairs)
