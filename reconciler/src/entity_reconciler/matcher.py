"""Fuzzy matchers over normalized company names and multi-key candidate blocks."""

from __future__ import annotations

import argparse
from collections import defaultdict
from collections.abc import Iterable, Mapping
from difflib import SequenceMatcher
from pathlib import Path

from entity_reconciler._fuzz import fuzz
from entity_reconciler.baseline import load_register_rows, write_matches_csv
from entity_reconciler.blocking import BlockingConfig, CandidateBlocker
from entity_reconciler.normalize import normalize_company_name


def reconcile_first_word_fuzzy(
    reg_a: Iterable[Mapping[str, str]],
    reg_b: Iterable[Mapping[str, str]],
    threshold: float = 0.85,
) -> set[tuple[str, str]]:
    """Block by first normalized token and match pairs using difflib SequenceMatcher."""
    b_buckets: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for row in reg_b:
        cleaned = normalize_company_name(row.get("name", ""))
        if not cleaned:
            continue
        first_word = cleaned.split()[0]
        b_buckets[first_word].append((row["record_id"].strip(), cleaned))

    matches: set[tuple[str, str]] = set()
    for row in reg_a:
        cleaned_a = normalize_company_name(row.get("name", ""))
        if not cleaned_a:
            continue
        first_word = cleaned_a.split()[0]
        aid = row["record_id"].strip()
        for bid, cleaned_b in b_buckets.get(first_word, ()):
            if cleaned_a == cleaned_b:
                matches.add((aid, bid))
                continue
            ratio = SequenceMatcher(None, cleaned_a, cleaned_b).ratio()
            if ratio >= threshold:
                matches.add((aid, bid))
    return matches


def reconcile_rare_token_fuzzy(
    reg_a: Iterable[Mapping[str, str]],
    reg_b: Iterable[Mapping[str, str]],
    threshold: float = 0.85,
    blocking_config: BlockingConfig | None = None,
) -> set[tuple[str, str]]:
    """Block with stopword-filtered multi-key index and score with difflib SequenceMatcher."""
    blocker = CandidateBlocker.build(reg_b, config=blocking_config)
    b_ids = blocker.b_ids
    b_names = blocker.b_norm_names
    matches: set[tuple[str, str]] = set()

    for row in reg_a:
        cleaned_a = normalize_company_name(row.get("name", ""))
        if not cleaned_a:
            continue
        aid = row["record_id"].strip()
        for idx in blocker.candidate_indices_for(row, norm_name=cleaned_a):
            cleaned_b = b_names[idx]
            if not cleaned_b:
                continue
            if (
                cleaned_a == cleaned_b
                or SequenceMatcher(None, cleaned_a, cleaned_b).ratio() >= threshold
            ):
                matches.add((aid, b_ids[idx]))
    return matches


def reconcile_rapidfuzz(
    reg_a: Iterable[Mapping[str, str]],
    reg_b: Iterable[Mapping[str, str]],
    threshold: float = 0.85,
    blocking_config: BlockingConfig | None = None,
) -> set[tuple[str, str]]:
    """Block with integer-indexed rare tokens and score names using rapidfuzz."""
    blocker = CandidateBlocker.build(reg_b, config=blocking_config)
    b_ids = blocker.b_ids
    b_names = blocker.b_norm_names
    cutoff = threshold * 100.0
    fuzz_ratio = fuzz.ratio
    matches: set[tuple[str, str]] = set()

    for row in reg_a:
        cleaned_a = normalize_company_name(row.get("name", ""))
        if not cleaned_a:
            continue
        aid = row["record_id"].strip()
        for idx in blocker.candidate_indices_for(row, norm_name=cleaned_a):
            cleaned_b = b_names[idx]
            if not cleaned_b:
                continue
            if (
                cleaned_a == cleaned_b
                or fuzz_ratio(cleaned_a, cleaned_b, score_cutoff=cutoff) >= cutoff
            ):
                matches.add((aid, b_ids[idx]))
    return matches


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for rapidfuzz entity matching."""
    parser = argparse.ArgumentParser(description="Run rapidfuzz entity reconciler.")
    parser.add_argument("register_a", type=Path, help="Path to register_a.csv")
    parser.add_argument("register_b", type=Path, help="Path to register_b.csv")
    parser.add_argument("matches_out", type=Path, help="Output matches.csv path")
    parser.add_argument("--threshold", type=float, default=0.85, help="Similarity threshold")
    args = parser.parse_args(argv)

    reg_a = load_register_rows(args.register_a)
    reg_b = load_register_rows(args.register_b)
    pairs = reconcile_rapidfuzz(reg_a, reg_b, threshold=args.threshold)
    write_matches_csv(pairs, args.matches_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
