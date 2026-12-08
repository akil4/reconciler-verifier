"""Naive fuzzy matching pass with basic suffix stripping and first-word blocking."""

from __future__ import annotations

import argparse
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from difflib import SequenceMatcher
from pathlib import Path

from entity_reconciler.baseline import load_register_rows, write_matches_csv

# Naive ordered list used in Commit 5 before token-boundary normalization.
NAIVE_LEGAL_SUFFIXES = (
    "private limited",
    "pvt limited",
    "incorporated",
    "corporation",
    "limited",
    "pte ltd",
    "company",
    "gmbh",
    "sarl",
    "ltda",
    "corp",
    "llc",
    "ltd",
    "inc",
    "plc",
    "pte",
    "pvt",
    "fze",
    "co",
    "sa",
    "ag",
    "bv",
    "nv",
    "kk",
)


def naive_clean_name(name: str) -> str:
    """Lowercase, strip dots and punctuation, and remove common legal suffixes."""
    text = name.lower().replace(".", "")
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    for suffix in NAIVE_LEGAL_SUFFIXES:
        text = text.replace(suffix, " ")
    return " ".join(text.split())


def reconcile_naive_fuzzy(
    reg_a: Iterable[Mapping[str, str]],
    reg_b: Iterable[Mapping[str, str]],
    threshold: float = 0.85,
) -> set[tuple[str, str]]:
    """Block by first cleaned token and match pairs using difflib SequenceMatcher."""
    b_buckets: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for row in reg_b:
        cleaned = naive_clean_name(row.get("name", ""))
        if not cleaned:
            continue
        first_word = cleaned.split()[0]
        b_buckets[first_word].append((row["record_id"].strip(), cleaned))

    matches: set[tuple[str, str]] = set()
    for row in reg_a:
        cleaned_a = naive_clean_name(row.get("name", ""))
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


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for Commit 5 naive fuzzy matching."""
    parser = argparse.ArgumentParser(description="Run naive fuzzy reconciler.")
    parser.add_argument("register_a", type=Path, help="Path to register_a.csv")
    parser.add_argument("register_b", type=Path, help="Path to register_b.csv")
    parser.add_argument("matches_out", type=Path, help="Output matches.csv path")
    parser.add_argument("--threshold", type=float, default=0.85, help="Similarity threshold")
    args = parser.parse_args(argv)

    reg_a = load_register_rows(args.register_a)
    reg_b = load_register_rows(args.register_b)
    pairs = reconcile_naive_fuzzy(reg_a, reg_b, threshold=args.threshold)
    write_matches_csv(pairs, args.matches_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
