from __future__ import annotations

from entity_reconciler.matcher import (
    naive_clean_name,
    reconcile_naive_fuzzy,
)


def test_naive_clean_name_strips_legal_suffixes_and_punctuation() -> None:
    assert naive_clean_name("LORORN CABLES PTE LTD") == "lororn cables"
    assert naive_clean_name("Lororn Cables Pte. Ltd.") == "lororn cables"
    assert naive_clean_name("Ulmavi Group Solutions S.A") == "ulmavi group solutions"


def test_reconcile_naive_fuzzy_matches_suffix_variants_and_minor_typos() -> None:
    reg_a = [
        {"record_id": "A000001", "name": "LORORN CABLES PTE LTD"},
        {"record_id": "A000002", "name": "Falavi NationalF inance GmbH"},
        {"record_id": "A000003", "name": ""},
    ]
    reg_b = [
        {"record_id": "B000010", "name": "Lororn Cables Pte. Ltd."},
        {"record_id": "B000011", "name": "Falavi National Finance gmbh"},
        {"record_id": "B000012", "name": "Unrelated Holdings LLC"},
    ]

    pairs = reconcile_naive_fuzzy(reg_a, reg_b, threshold=0.85)
    assert ("A000001", "B000010") in pairs
    assert ("A000002", "B000011") in pairs
    assert all(a != "A000003" for a, _ in pairs)
