from __future__ import annotations

import pytest
from entity_reconciler.fields import (
    cities_match,
    compare_incorporated,
    normalize_address,
    normalize_city,
    parse_incorporated,
)
from entity_reconciler.scorer import reconcile_multifield, score_candidate_pair


@pytest.mark.parametrize(
    ("raw_a", "raw_b", "expected"),
    [
        ("1999-06-21", "21 Jun 1999", "exact"),
        ("08/06/1986", "06/08/1986", "exact"),
        ("1986-06-08", "08/06/1986", "exact"),
        ("05/18/2016", "2016-05-18", "exact"),
        ("20/03/1960", "20 Mar 1960", "exact"),
        ("1959", "1959-06-24", "year"),
        ("2016", "05/18/2016", "year"),
        ("1959-06-24", "1959-08-01", "mismatch"),
        ("1956", "1965", "mismatch"),
        ("0000-00-00", "2020-01-01", "missing"),
        ("-", "1999-06-21", "missing"),
        ("N/A", "", "missing"),
    ],
)
def test_compare_incorporated_handles_multi_formats_and_ambiguous_slash_dates(
    raw_a: str,
    raw_b: str,
    expected: str,
) -> None:
    assert compare_incorporated(parse_incorporated(raw_a), parse_incorporated(raw_b)) == expected


@pytest.mark.parametrize(
    ("city_a", "city_b", "expected"),
    [
        ("Jaipur", "jaipur", True),
        ("Singapore", "SIN", True),
        ("ABU", "Abu Dhabi", True),
        ("170 Export Promotion Zone, Singapore", "SIN", True),
        ("234 Tower, New York", "New York", True),
        ("Edinburgh", "Lille", False),
        ("New York", "New Delhi", False),
        ("", "Paris", None),
        ("-", "Paris", None),
    ],
)
def test_cities_match_handles_abbreviations_and_address_prefixes(
    city_a: str,
    city_b: str,
    expected: bool | None,
) -> None:
    assert cities_match(normalize_city(city_a), normalize_city(city_b)) is expected


def test_normalize_address_strips_punctuation_and_folds_ascii() -> None:
    assert normalize_address("266 Works, Manchester") == "266 works manchester"
    assert normalize_address("100 Phase II, München") == "100 phase ii munchen"
    assert normalize_address("N/A") == ""


def test_score_candidate_pair_and_reconcile_multifield_reject_cross_jurisdiction_fakes() -> None:
    reg_a = [
        {
            "record_id": "A000001",
            "name": "ORVUNA INTERNATIONAL CABLES KK",
            "jurisdiction": "JP",
            "city": "Fukuoka",
            "address_line": "",
            "incorporated": "08/06/1986",
        },
        {
            "record_id": "A000002",
            "name": "Mahenust  and Sons Infrastructure Private Limited",
            "jurisdiction": "IN",
            "city": "Jaipur",
            "address_line": "",
            "incorporated": "21 Jun 1956",
        },
        {
            "record_id": "A000003",
            "name": "Gautavi Capital Inc",
            "jurisdiction": "US",
            "city": "Chicago",
            "address_line": "365 Chambers, Chicago",
            "incorporated": "24/06/1958",
        },
    ]
    reg_b = [
        {
            "record_id": "B000010",
            "name": "ORVUNA INTL. CABLES KK",
            "jurisdiction": "",
            "city": "Fukuoka",
            "address_line": "393 Compound, Fukuoka",
            "incorporated": "06/08/1986",
        },
        {
            "record_id": "B000011",
            "name": "Mahenind and Sons Infrastructure Pte Ltd",
            "jurisdiction": "SG",
            "city": "Singapore",
            "address_line": "366 Works, Singapore",
            "incorporated": "11/17/1965",
        },
        {
            "record_id": "B000012",
            "name": "Gautavi Capital Inc",
            "jurisdiction": "BR",
            "city": "",
            "address_line": "88 Tower, Sao Paulo",
            "incorporated": "2019-03-28",
        },
    ]

    assert score_candidate_pair(reg_a[0], reg_b[0]) > score_candidate_pair(reg_a[1], reg_b[1])
    pairs = reconcile_multifield(reg_a, reg_b)
    assert ("A000001", "B000010") in pairs
    assert ("A000002", "B000011") not in pairs
    assert ("A000003", "B000012") not in pairs


def test_reconcile_multifield_rejects_sibling_subsidiaries_in_same_jurisdiction() -> None:
    reg_a = [
        {
            "record_id": "A000023",
            "name": "Ulmavi Group Solutions SA",
            "jurisdiction": "FR",
            "city": "Paris",
            "address_line": "236 Industrial Estate, Paris",
            "incorporated": "",
        },
        {
            "record_id": "A000139",
            "name": "Hirazon National Bearings Limited",
            "jurisdiction": "IN",
            "city": "Ahmedabad",
            "address_line": "196 Trade Centre, Ahmedabad",
            "incorporated": "",
        },
        {
            "record_id": "A000248",
            "name": "Lorura Brothers Fasteners SA",
            "jurisdiction": "BR",
            "city": "Sao Paulo",
            "address_line": "188 Phase II, Sao Paulo",
            "incorporated": "",
        },
        {
            "record_id": "A000406",
            "name": "Quinust Motors bv",
            "jurisdiction": "AE",
            "city": "",
            "address_line": "",
            "incorporated": "2000-10-04",
        },
    ]
    reg_b = [
        {
            "record_id": "B045815",
            "name": "ULMAVI GROUP CASTINGS SARL",
            "jurisdiction": "FR",
            "city": "Paris",
            "address_line": "",
            "incorporated": "",
        },
        {
            "record_id": "B004255",
            "name": "HIRAZON INTERNATIONAL ADHESIVES PVT LIMITED",
            "jurisdiction": "IN",
            "city": "Ahmedabad",
            "address_line": "324 Tower, Ahmedabad",
            "incorporated": "",
        },
        {
            "record_id": "B017246",
            "name": "Lorura Brothers Agro Ltda",
            "jurisdiction": "BR",
            "city": "Sao Paulo",
            "address_line": "",
            "incorporated": "07/12/2020",
        },
        {
            "record_id": "B049879",
            "name": "Quinind Motors A.G.",
            "jurisdiction": "AE",
            "city": "Dubai",
            "address_line": "",
            "incorporated": "",
        },
    ]

    pairs = reconcile_multifield(reg_a, reg_b)
    assert pairs == set()


def test_reconcile_multifield_keeps_space_split_and_truncated_true_matches() -> None:
    reg_a = [
        {
            "record_id": "A000010",
            "name": "Ingot Brothers HoldingsI ncorporated",
            "jurisdiction": "US",
            "city": "New York",
            "address_line": "",
            "incorporated": "",
        },
        {
            "record_id": "A000011",
            "name": "Fennel & CoMinerals SA",
            "jurisdiction": "BR",
            "city": "Rio de Janeiro",
            "address_line": "",
            "incorporated": "2020",
        },
        {
            "record_id": "A000012",
            "name": "YORYER UNIT",
            "jurisdiction": "JP",
            "city": "Fukuoka",
            "address_line": "",
            "incorporated": "",
        },
        {
            "record_id": "A000013",
            "name": "Northgate Enterprises KK",
            "jurisdiction": "JP",
            "city": "Tokyo",
            "address_line": "",
            "incorporated": "",
        },
    ]
    reg_b = [
        {
            "record_id": "B000020",
            "name": "Ingot Brothers Holdings Inc.",
            "jurisdiction": "US",
            "city": "New York",
            "address_line": "",
            "incorporated": "",
        },
        {
            "record_id": "B000021",
            "name": "Fennel & Co Minerals S.A",
            "jurisdiction": "BR",
            "city": "RIO",
            "address_line": "",
            "incorporated": "2020-09-26",
        },
        {
            "record_id": "B000022",
            "name": "YORYER UNITED SEEDS KABUSHIKI KAISHA",
            "jurisdiction": "JP",
            "city": "Fukuoka",
            "address_line": "",
            "incorporated": "05/10/1995",
        },
        {
            "record_id": "B000023",
            "name": "Northgate Enterprises Kabushik Kaisha",
            "jurisdiction": "JP",
            "city": "Tokyo",
            "address_line": "208 Works, Tokyo",
            "incorporated": "",
        },
    ]

    pairs = reconcile_multifield(reg_a, reg_b)
    assert pairs == {
        ("A000010", "B000020"),
        ("A000011", "B000021"),
        ("A000012", "B000022"),
        ("A000013", "B000023"),
    }
