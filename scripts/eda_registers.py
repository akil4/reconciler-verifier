"""Exploratory data analysis for Problem A register CSVs and sample_key.csv."""

from __future__ import annotations

import argparse
import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

COLUMNS = (
    "record_id",
    "name",
    "jurisdiction",
    "city",
    "address_line",
    "incorporated",
    "registry_ref",
)

DATE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("empty", re.compile(r"^$")),
    ("iso_ymd", re.compile(r"^\d{4}-\d{2}-\d{2}$")),
    ("dmy_slash", re.compile(r"^\d{2}/\d{2}/\d{4}$")),
    ("ymd_slash", re.compile(r"^\d{4}/\d{2}/\d{2}$")),
    ("d_mon_yyyy", re.compile(r"^\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}$")),
    ("mon_d_yyyy", re.compile(r"^[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4}$")),
    ("year_only", re.compile(r"^\d{4}$")),
)

PLACEHOLDER_STRINGS = frozenset({"-", "N/A", "n/a", "NA", "null", "NULL", "None", "none"})


def classify_date(value: str) -> str:
    """Return a format bucket label for an incorporated date string."""
    stripped = value.strip()
    for label, pattern in DATE_PATTERNS:
        if pattern.match(stripped):
            return label
    return "other"


def load_register(path: Path) -> dict[str, dict[str, str]]:
    """Load a register CSV keyed by record_id."""
    records: dict[str, dict[str, str]] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            records[row["record_id"]] = row
    return records


def summarize_register(name: str, records: dict[str, dict[str, str]]) -> dict[str, object]:
    """Compute missingness, token frequencies, and format distributions for a register."""
    total = len(records)
    empty_counts: Counter[str] = Counter()
    placeholders: Counter[tuple[str, str]] = Counter()
    date_formats: Counter[str] = Counter()
    jurisdictions: Counter[str] = Counter()
    cities: Counter[str] = Counter()
    first_words: Counter[str] = Counter()
    all_tokens: Counter[str] = Counter()

    for row in records.values():
        for col in COLUMNS:
            val = row.get(col, "").strip()
            if not val:
                empty_counts[col] += 1
            elif val in PLACEHOLDER_STRINGS:
                placeholders[(col, val)] += 1
        date_formats[classify_date(row.get("incorporated", ""))] += 1
        jur = row.get("jurisdiction", "").strip()
        if jur:
            jurisdictions[jur] += 1
        city = row.get("city", "").strip()
        if city:
            cities[city] += 1

        tokens = re.findall(r"[a-z0-9]+", row.get("name", "").lower())
        if tokens:
            first_words[tokens[0]] += 1
            all_tokens.update(set(tokens))

    return {
        "name": name,
        "rows": total,
        "empty_counts": empty_counts,
        "placeholders": placeholders,
        "date_formats": date_formats,
        "jurisdictions": jurisdictions,
        "cities": cities,
        "first_words": first_words,
        "all_tokens": all_tokens,
    }


def analyze_sample_key(
    key_path: Path,
    reg_a: dict[str, dict[str, str]],
    reg_b: dict[str, dict[str, str]],
) -> dict[str, object]:
    """Analyze cardinality, match rate, and paired differences in sample_key.csv."""
    a_to_b: dict[str, list[str]] = defaultdict(list)
    b_to_a: dict[str, list[str]] = defaultdict(list)
    raw_rows = 0

    with key_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            raw_rows += 1
            aid = row["a_record_id"].strip()
            bid = row["b_record_id"].strip()
            if bid:
                a_to_b[aid].append(bid)
                b_to_a[bid].append(aid)
            else:
                a_to_b.setdefault(aid, [])

    a_card = Counter(len(bids) for bids in a_to_b.values())
    b_card = Counter(len(aids) for aids in b_to_a.values())

    pair_diffs: Counter[str] = Counter()
    city_diffs: Counter[tuple[str, str]] = Counter()
    examples: list[tuple[dict[str, str], dict[str, str]]] = []
    for aid, bids in a_to_b.items():
        if aid not in reg_a:
            pair_diffs["missing_a_in_reg_a"] += 1
            continue
        ra = reg_a[aid]
        for bid in bids:
            if bid not in reg_b:
                pair_diffs["missing_b_in_reg_b"] += 1
                continue
            rb = reg_b[bid]
            pair_diffs["total_matched_pairs"] += 1
            if ra["name"] == rb["name"]:
                pair_diffs["exact_raw_name"] += 1
            if ra["name"].lower() == rb["name"].lower():
                pair_diffs["exact_lower_name"] += 1

            ja, jb = ra["jurisdiction"].strip(), rb["jurisdiction"].strip()
            if ja and jb:
                pair_diffs["jur_both_present"] += 1
                if ja == jb:
                    pair_diffs["jur_equal"] += 1
                else:
                    pair_diffs["jur_conflict"] += 1

            ca, cb = ra["city"].strip(), rb["city"].strip()
            if ca and cb:
                pair_diffs["city_both_present"] += 1
                if ca.lower() == cb.lower():
                    pair_diffs["city_equal_ci"] += 1
                else:
                    pair_diffs["city_diff_ci"] += 1
                    city_diffs[(ca, cb)] += 1

            da, db = ra["incorporated"].strip(), rb["incorporated"].strip()
            if da and db:
                pair_diffs["date_both_present"] += 1
                if da == db:
                    pair_diffs["date_exact_str"] += 1

            ref_a, ref_b = ra["registry_ref"].strip(), rb["registry_ref"].strip()
            if ref_a and ref_b:
                pair_diffs["ref_both_present"] += 1
                if ref_a[1:] == ref_b[1:]:
                    pair_diffs["ref_same_digits"] += 1

            if len(examples) < 12:
                examples.append((ra, rb))

    sampled_ids = set(a_to_b)
    sampled_empty_jur = sum(
        1 for aid in sampled_ids if aid in reg_a and not reg_a[aid]["jurisdiction"].strip()
    )
    unsampled_ids = set(reg_a) - sampled_ids
    unsampled_empty_jur = sum(
        1 for aid in unsampled_ids if not reg_a[aid]["jurisdiction"].strip()
    )

    return {
        "raw_rows": raw_rows,
        "unique_a": len(a_to_b),
        "unique_b": len(b_to_a),
        "a_cardinality": a_card,
        "b_cardinality": b_card,
        "pair_diffs": pair_diffs,
        "city_diffs": city_diffs,
        "examples": examples,
        "sampled_empty_jur_pct": (100.0 * sampled_empty_jur / len(sampled_ids))
        if sampled_ids
        else 0.0,
        "unsampled_empty_jur_pct": (100.0 * unsampled_empty_jur / len(unsampled_ids))
        if unsampled_ids
        else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Profile Problem A register CSVs.")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data/raw/problem_a"),
        help="Directory holding register_a.csv, register_b.csv, and sample_key.csv.",
    )
    args = parser.parse_args()

    reg_a = load_register(args.data_dir / "register_a.csv")
    reg_b = load_register(args.data_dir / "register_b.csv")
    sum_a = summarize_register("register_a", reg_a)
    sum_b = summarize_register("register_b", reg_b)
    key_stats = analyze_sample_key(args.data_dir / "sample_key.csv", reg_a, reg_b)

    for summary in (sum_a, sum_b):
        rows = summary["rows"]
        print(f"## {summary['name']} ({rows:,} rows)")
        print("Empty fields:")
        for col in COLUMNS:
            cnt = summary["empty_counts"][col]
            print(f"  {col}: {cnt:,} ({100.0 * cnt / rows:.1f}%)")
        print("Placeholder strings:", dict(summary["placeholders"]))
        print("Date formats:", dict(summary["date_formats"]))
        print("Unique jurisdictions:", len(summary["jurisdictions"]))
        print("Top jurisdictions:", summary["jurisdictions"].most_common(10))
        print("Unique cities:", len(summary["cities"]))
        print("Top first words:", summary["first_words"].most_common(10))
        print("Top doc-freq tokens:", summary["all_tokens"].most_common(15))
        print()

    print("## sample_key.csv")
    print("Raw rows:", key_stats["raw_rows"])
    print("Unique a_record_id:", key_stats["unique_a"])
    print("Unique b_record_id:", key_stats["unique_b"])
    print("Matches per A record:", dict(sorted(key_stats["a_cardinality"].items())))
    print("Matches per B record:", dict(sorted(key_stats["b_cardinality"].items())))
    print("Pair diffs:", dict(key_stats["pair_diffs"]))
    print("Top city diffs:", key_stats["city_diffs"].most_common(12))
    print(
        f"Empty jurisdiction rate: sampled={key_stats['sampled_empty_jur_pct']:.2f}% "
        f"vs unsampled={key_stats['unsampled_empty_jur_pct']:.2f}%"
    )


if __name__ == "__main__":
    main()
