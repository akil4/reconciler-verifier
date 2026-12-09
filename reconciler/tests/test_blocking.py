from __future__ import annotations

from entity_reconciler.blocking import BlockingConfig, CandidateBlocker, squash_repeats
from entity_reconciler.matcher import reconcile_rare_token_fuzzy


def test_squash_repeats_collapses_consecutive_duplicate_letters() -> None:
    assert squash_repeats("yorryer") == "yoryer"
    assert squash_repeats("infrastruucture") == "infrastructure"
    assert squash_repeats("sysstems") == "systems"


def test_blocker_drops_high_frequency_stopwords_and_caps_buckets() -> None:
    reg_b = [
        {"record_id": f"B{i:06d}", "name": f"Global Allied Stem{i} Ltd", "jurisdiction": "US"}
        for i in range(20)
    ]
    reg_b.append(
        {
            "record_id": "B000999",
            "name": "Global Allied Kalind Steel Ltd",
            "jurisdiction": "DE",
            "address_line": "",
        }
    )
    reg_a = [
        {
            "record_id": "A000001",
            "name": "Global Allied Kalind Steel Inc",
            "jurisdiction": "DE",
            "address_line": "",
        }
    ]

    cfg = BlockingConfig(
        stopword_ratio=0.5,
        min_stopword_df=5,
        single_token_ratio=0.2,
        min_single_df=2,
        max_bucket_size=5,
    )
    blocker = CandidateBlocker.build(reg_b, config=cfg)

    assert "global" in blocker.stopwords
    assert "allied" in blocker.stopwords
    cands = blocker.candidates_for(reg_a[0])
    assert "B000999" in cands
    assert len(cands) == 1


def test_blocker_recovers_first_word_and_middle_word_typos_missed_by_first_word_blocking() -> None:
    reg_b = [
        {
            "record_id": "B000010",
            "name": "Yoryer Granite Inc.",
            "jurisdiction": "US",
            "address_line": "",
        },
        {
            "record_id": "B000011",
            "name": "PRAKASH TECHNOLOGIES SARL",
            "jurisdiction": "FR",
            "address_line": "",
        },
        {
            "record_id": "B000012",
            "name": "Bharan Group Txetiles Limited",
            "jurisdiction": "IN",
            "address_line": "",
        },
        {
            "record_id": "B000013",
            "name": "Kalyan Internaitonal Pigments Ltda.",
            "jurisdiction": "BR",
            "address_line": "",
        },
    ]
    blocker = CandidateBlocker.build(reg_b)

    assert "B000010" in blocker.candidates_for(
        {
            "record_id": "A000001",
            "name": "YORRYER GRANITE INC",
            "jurisdiction": "",
            "address_line": "",
        }
    )
    assert "B000011" in blocker.candidates_for(
        {
            "record_id": "A000002",
            "name": "Prakah Tech Sarl",
            "jurisdiction": "FR",
            "address_line": "",
        }
    )
    assert "B000012" in blocker.candidates_for(
        {
            "record_id": "A000003",
            "name": "Bharan Group Textiles Ltd",
            "jurisdiction": "IN",
            "address_line": "",
        }
    )
    assert "B000013" in blocker.candidates_for(
        {
            "record_id": "A000004",
            "name": "Kalyan International Pigments Ltda",
            "jurisdiction": "BR",
            "address_line": "",
        }
    )


def test_blocker_handles_all_stopword_names_and_shared_addresses() -> None:
    reg_b = [
        {
            "record_id": "B000020",
            "name": "Global Group Ltd",
            "jurisdiction": "GB",
            "address_line": "",
        },
        {
            "record_id": "B000021",
            "name": "Global Group Inc",
            "jurisdiction": "GB",
            "address_line": "",
        },
        {
            "record_id": "B000022",
            "name": "Lorind Brothers Glass Corporation",
            "jurisdiction": "",
            "address_line": "266 Works, Manchester",
        },
    ]
    cfg = BlockingConfig(stopword_ratio=0.5, min_stopword_df=1, max_bucket_size=20)
    blocker = CandidateBlocker.build(reg_b, config=cfg)

    cands_stopword = blocker.candidates_for(
        {
            "record_id": "A000010",
            "name": "Global Group Limited",
            "jurisdiction": "GB",
            "address_line": "",
        }
    )
    assert {"B000020", "B000021"} <= cands_stopword

    cands_addr = blocker.candidates_for(
        {
            "record_id": "A000011",
            "name": "YORAVI INTERNATIONAL ENTERPRISES CORP",
            "jurisdiction": "GB",
            "address_line": "266 Works, Manchester",
        }
    )
    assert "B000022" in cands_addr


def test_reconcile_rare_token_fuzzy_matches_first_word_typo_missed_earlier() -> None:
    reg_a = [
        {"record_id": "A000001", "name": "YORRYER GRANITE INC", "jurisdiction": "US"},
        {"record_id": "A000002", "name": "Prakah Tech Sarl", "jurisdiction": "FR"},
    ]
    reg_b = [
        {"record_id": "B000010", "name": "Yoryer Granite Inc.", "jurisdiction": "US"},
        {"record_id": "B000011", "name": "PRAKASH TECHNOLOGIES SARL", "jurisdiction": "FR"},
    ]

    pairs = reconcile_rare_token_fuzzy(reg_a, reg_b, threshold=0.85)
    assert pairs == {("A000001", "B000010"), ("A000002", "B000011")}
