"""Naive lowercased exact-name baseline for Problem A entity reconciliation."""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path


def basic_normalize_name(name: str) -> str:
    """Lowercase a company name and collapse internal whitespace."""
    return " ".join(name.lower().split())


def load_register_rows(path: Path) -> list[dict[str, str]]:
    """Read all rows from a Problem A register CSV."""
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def reconcile_exact_baseline(
    reg_a: Iterable[Mapping[str, str]],
    reg_b: Iterable[Mapping[str, str]],
) -> set[tuple[str, str]]:
    """Match rows whose lowercased, whitespace-collapsed names are identical."""
    b_by_name: dict[str, list[str]] = defaultdict(list)
    for row in reg_b:
        key = basic_normalize_name(row.get("name", ""))
        if key:
            b_by_name[key].append(row["record_id"].strip())

    matches: set[tuple[str, str]] = set()
    for row in reg_a:
        key = basic_normalize_name(row.get("name", ""))
        if not key:
            continue
        aid = row["record_id"].strip()
        for bid in b_by_name.get(key, ()):
            matches.add((aid, bid))
    return matches


def write_matches_csv(pairs: Iterable[tuple[str, str]], path: Path) -> None:
    """Write predicted (a_record_id, b_record_id) pairs without a header row."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        for aid, bid in sorted(pairs):
            writer.writerow((aid, bid))


def run_baseline_cli(argv: list[str] | None = None) -> int:
    """CLI entrypoint running the exact-name baseline on register A and B CSVs."""
    parser = argparse.ArgumentParser(description="Run naive exact-name baseline.")
    parser.add_argument("register_a", type=Path, help="Path to register_a.csv")
    parser.add_argument("register_b", type=Path, help="Path to register_b.csv")
    parser.add_argument("matches_out", type=Path, help="Output matches.csv path")
    args = parser.parse_args(argv)

    reg_a = load_register_rows(args.register_a)
    reg_b = load_register_rows(args.register_b)
    pairs = reconcile_exact_baseline(reg_a, reg_b)
    write_matches_csv(pairs, args.matches_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(run_baseline_cli())
