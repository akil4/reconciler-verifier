from __future__ import annotations

import pytest
from entity_reconciler.normalize import normalize_company_name


@pytest.mark.parametrize(
    ("raw_name", "expected"),
    [
        # Substring corruption regression cases from Commit 5
        ("Prasavi  National Metals PLC", "prasavi national metals"),
        ("Corith Imports Castings gmbh", "corith imports castings"),
        ("Falesh Global Packaging L.L.C.", "falesh global packaging"),
        # Dotted and multi-word legal suffixes
        ("LORORN CABLES PTE LTD", "lororn cables"),
        ("Lororn Cables Pte. Ltd.", "lororn cables"),
        ("Ulmavi Group Solutions S.A", "ulmavi group solutions"),
        ("Prasavi National Metals P.L.C.", "prasavi national metals"),
        ("Shantuna Overseas Seeds Kabushiki Kaisha", "shantuna overseas seeds"),
        ("Narayan Group Finance Aktiengesellschaft", "narayan group finance"),
        ("Mahenust  and Sons Infrastructure Private Limited", "mahenust and sons infrastructure"),
        ("Mahenust & Sons Infrastructure Pvt Limited", "mahenust and sons infrastructure"),
        ("Mahenust & Sons Infrastructure P. Ltd.", "mahenust and sons infrastructure"),
        # Business abbreviations and symbols
        ("ORVUNA INTL. CABLES KK", "orvuna international cables"),
        ("Nimbus O/S Fasteners Limited", "nimbus overseas fasteners"),
        ("TEJASIKA BROS. TEXTILES INC", "tejasika brothers textiles"),
        ("Kalyan Group Engg. AG", "kalyan group engineering"),
        ("Prakah Tech Sarl", "prakah technologies"),
        # Leading words that resemble legal forms must remain intact
        ("Limited Brands LLC", "limited brands"),
        ("United Packaging Co, Ltd", "united packaging"),
        # Unicode folding
        ("München Packaging GmbH", "munchen packaging"),
        ("São Paulo Logistics LTDA", "sao paulo logistics"),
        # Missing-word fallback when only legal tokens exist
        ("Co Ltd", "co ltd"),
        ("Pte. Ltd.", "pte ltd"),
        # Empty and placeholder values
        ("", ""),
        ("   ", ""),
        ("-", ""),
        ("N/A", ""),
    ],
)
def test_normalize_company_name(raw_name: str, expected: str) -> None:
    assert normalize_company_name(raw_name) == expected
