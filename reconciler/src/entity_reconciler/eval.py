"""Evaluation and format validation utilities for entity matching outputs."""

from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

A_ID_RE = re.compile(r"^A\d{6}$")
B_ID_RE = re.compile(r"^B\d{6}$")


@dataclass(frozen=True)
class SampleKey:
    """Ground-truth matches for a sampled subset of register A record IDs."""

    sampled_a_ids: frozenset[str]
    true_pairs: frozenset[tuple[str, str]]


@dataclass(frozen=True)
class EvaluationMetrics:
    """Precision, recall, F1 on sample_key, plus full-output diagnostics."""

    tp: int
    fp: int
    fn: int
    precision: float
    recall: float
    f1: float
    total_predicted: int
    sampled_predicted: int
    matched_a_total: int
    matched_a_sample: int


@dataclass(frozen=True)
class FormatCheckResult:
    """Result of validating matches.csv against headerless schema and ID rules."""

    ok: bool
    unique_pairs: int
    errors: tuple[str, ...]


def load_sample_key(path: Path) -> SampleKey:
    """Load sampled register A IDs and their positive (a_record_id, b_record_id) pairs."""
    sampled_a: set[str] = set()
    true_pairs: set[tuple[str, str]] = set()

    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            aid = row["a_record_id"].strip()
            bid = row["b_record_id"].strip()
            if not aid:
                continue
            sampled_a.add(aid)
            if bid:
                true_pairs.add((aid, bid))

    return SampleKey(
        sampled_a_ids=frozenset(sampled_a),
        true_pairs=frozenset(true_pairs),
    )


def load_matches_csv(path: Path) -> set[tuple[str, str]]:
    """Load predicted headerless (a_record_id, b_record_id) pairs from CSV."""
    pairs: set[tuple[str, str]] = set()
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.reader(handle):
            if not row or (len(row) == 1 and not row[0].strip()):
                continue
            if len(row) != 2:
                raise ValueError(f"Expected 2 columns per row, got {len(row)}: {row!r}")
            pairs.add((row[0].strip(), row[1].strip()))
    return pairs


def evaluate_matches(
    predicted_pairs: set[tuple[str, str]],
    sample_key: SampleKey,
) -> EvaluationMetrics:
    """Compute precision, recall, F1 on sample_key A records and global output counts."""
    sampled_pred = {(a, b) for (a, b) in predicted_pairs if a in sample_key.sampled_a_ids}
    tp = len(sampled_pred & sample_key.true_pairs)
    fp = len(sampled_pred - sample_key.true_pairs)
    fn = len(sample_key.true_pairs - sampled_pred)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    matched_a_total = len({a for (a, _) in predicted_pairs})
    matched_a_sample = len({a for (a, _) in sampled_pred})

    return EvaluationMetrics(
        tp=tp,
        fp=fp,
        fn=fn,
        precision=precision,
        recall=recall,
        f1=f1,
        total_predicted=len(predicted_pairs),
        sampled_predicted=len(sampled_pred),
        matched_a_total=matched_a_total,
        matched_a_sample=matched_a_sample,
    )


def summarize_cardinality(predicted_pairs: set[tuple[str, str]]) -> dict[int, int]:
    """Return distribution of predicted match counts per matched A record."""
    counts: dict[str, list[str]] = defaultdict(list)
    for aid, bid in predicted_pairs:
        counts[aid].append(bid)
    return dict(sorted(Counter(len(bids) for bids in counts.values()).items()))


def validate_matches_format(path: Path) -> FormatCheckResult:
    """Validate matches.csv headerless schema, ID syntax, and uniqueness."""
    errors: list[str] = []
    seen: set[tuple[str, str]] = set()
    rows = 0

    try:
        with path.open(newline="", encoding="utf-8") as handle:
            for idx, row in enumerate(csv.reader(handle), start=1):
                if not row or (len(row) == 1 and not row[0].strip()):
                    continue
                rows += 1
                if idx == 1 and row[:2] == ["a_record_id", "b_record_id"]:
                    errors.append(
                        "line 1: looks like a header row. matches.csv must have NO header."
                    )
                    continue
                if len(row) != 2:
                    errors.append(f"line {idx}: {len(row)} columns, expected exactly 2")
                    continue
                aid, bid = row[0].strip(), row[1].strip()
                if not A_ID_RE.match(aid):
                    errors.append(f"line {idx}: {aid!r} is not an A-record id (expected A123456)")
                if not B_ID_RE.match(bid):
                    errors.append(f"line {idx}: {bid!r} is not a B-record id (expected B123456)")
                if (aid, bid) in seen:
                    errors.append(f"line {idx}: duplicate pair {aid},{bid}")
                seen.add((aid, bid))
                if len(errors) > 20:
                    errors.append("... stopping after 20 problems")
                    break
    except FileNotFoundError:
        return FormatCheckResult(ok=False, unique_pairs=0, errors=(f"no such file: {path}",))
    except UnicodeDecodeError as exc:
        return FormatCheckResult(
            ok=False,
            unique_pairs=0,
            errors=(f"{path} is not valid UTF-8 ({exc})",),
        )

    if rows == 0:
        return FormatCheckResult(ok=False, unique_pairs=0, errors=("the file is empty",))

    return FormatCheckResult(ok=not errors, unique_pairs=len(seen), errors=tuple(errors))


def run_external_checker(checker_path: Path, matches_path: Path) -> int:
    """Invoke an external format-check script and return its exit code."""
    proc = subprocess.run(
        [sys.executable, str(checker_path), str(matches_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.stdout:
        print(proc.stdout.strip())
    if proc.stderr:
        print(proc.stderr.strip(), file=sys.stderr)
    return proc.returncode


def main(argv: list[str] | None = None) -> int:
    """Validate matches.csv format and score predictions against sample_key.csv."""
    parser = argparse.ArgumentParser(description="Evaluate reconciler matches.csv.")
    parser.add_argument("--matches", type=Path, required=True, help="Path to matches.csv")
    parser.add_argument(
        "--sample-key",
        type=Path,
        default=Path("data/raw/registers/sample_key.csv"),
        help="Path to sample_key.csv",
    )
    parser.add_argument(
        "--format-checker",
        type=Path,
        default=None,
        help="Optional path to an external format-check script",
    )
    parser.add_argument(
        "--format-only",
        action="store_true",
        help="Validate matches.csv schema without scoring against sample_key.csv",
    )
    args = parser.parse_args(argv)

    fmt = validate_matches_format(args.matches)
    if not fmt.ok:
        for err in fmt.errors:
            print(f"FORMAT ERROR: {err}", file=sys.stderr)
        return 1

    if args.format_checker is not None:
        code = run_external_checker(args.format_checker, args.matches)
        if code != 0:
            return code

    print(f"Format OK: {fmt.unique_pairs:,} unique pairs")
    if args.format_only:
        return 0

    predicted = load_matches_csv(args.matches)
    sample_key = load_sample_key(args.sample_key)
    metrics = evaluate_matches(predicted, sample_key)
    card = summarize_cardinality(predicted)

    print(
        f"Sample key A records: {len(sample_key.sampled_a_ids):,} "
        f"(true pairs: {len(sample_key.true_pairs):,})"
    )
    print(f"TP={metrics.tp:,}  FP={metrics.fp:,}  FN={metrics.fn:,}")
    print(
        f"Precision={metrics.precision:.4f}  Recall={metrics.recall:.4f}  F1={metrics.f1:.4f}"
    )
    print(
        f"Predicted total={metrics.total_predicted:,} (matched A={metrics.matched_a_total:,}) | "
        f"sampled={metrics.sampled_predicted:,} (matched A={metrics.matched_a_sample:,})"
    )
    print(f"Predicted matches per matched A record: {card}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
