from __future__ import annotations

from entity_reconciler.matcher import reconcile_first_word_fuzzy


def test_reconcile_first_word_fuzzy_matches_suffix_and_abbreviation_variants() -> None:
    reg_a = [
        {"record_id": "A000001", "name": "LORORN CABLES PTE LTD"},
        {"record_id": "A000002", "name": "Falavi NationalF inance GmbH"},
        {"record_id": "A000003", "name": "Prasavi  National Metals PLC"},
        {"record_id": "A000004", "name": "Co Ltd"},
        {"record_id": "A000005", "name": ""},
    ]
    reg_b = [
        {"record_id": "B000010", "name": "Lororn Cables Pte. Ltd."},
        {"record_id": "B000011", "name": "Falavi National Finance gmbh"},
        {"record_id": "B000012", "name": "Prasavi National Metals P.L.C."},
        {"record_id": "B000013", "name": "Co. Ltd."},
        {"record_id": "B000014", "name": "Unrelated Holdings LLC"},
    ]

    pairs = reconcile_first_word_fuzzy(reg_a, reg_b, threshold=0.85)
    assert ("A000001", "B000010") in pairs
    assert ("A000002", "B000011") in pairs
    assert ("A000003", "B000012") in pairs
    assert ("A000004", "B000013") in pairs
    assert all(a != "A000005" for a, _ in pairs)
