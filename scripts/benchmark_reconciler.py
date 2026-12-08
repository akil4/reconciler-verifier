"""Benchmark Problem A reconciliation stages against sample_key.csv."""

from __future__ import annotations

import argparse
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "reconciler" / "src"))

from entity_reconciler.baseline import (  # noqa: E402
    load_register_rows,
    reconcile_exact_baseline,
    write_matches_csv,
)
from entity_reconciler.eval import (  # noqa: E402
    evaluate_matches,
    load_sample_key,
    run_official_checker,
    summarize_cardinality,
    validate_matches_format,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark a reconciler stage.")
    parser.add_argument(
        "--stage",
        choices=("baseline",),
        default="baseline",
        help="Reconciler stage to benchmark.",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data/raw/problem_a"),
        help="Directory holding register_a.csv, register_b.csv, sample_key.csv, check_format.py.",
    )
    args = parser.parse_args()

    reg_a_path = args.data_dir / "register_a.csv"
    reg_b_path = args.data_dir / "register_b.csv"
    key_path = args.data_dir / "sample_key.csv"
    checker_path = args.data_dir / "check_format.py"

    tracemalloc.start()
    t0 = time.perf_counter()
    reg_a = load_register_rows(reg_a_path)
    reg_b = load_register_rows(reg_b_path)
    pairs = reconcile_exact_baseline(reg_a, reg_b)
    with tempfile.TemporaryDirectory() as tmp_dir:
        out_path = Path(tmp_dir) / "matches.csv"
        write_matches_csv(pairs, out_path)
        elapsed = time.perf_counter() - t0
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        fmt = validate_matches_format(out_path)
        if not fmt.ok:
            print(f"Format check failed: {fmt.errors}", file=sys.stderr)
            return 1
        if checker_path.exists():
            rc = run_official_checker(checker_path, out_path)
            if rc != 0:
                return rc

    sample_key = load_sample_key(key_path)
    metrics = evaluate_matches(pairs, sample_key)
    card = summarize_cardinality(pairs)
    peak_mib = peak_bytes / (1024 * 1024)

    print(f"Stage: {args.stage}")
    print(f"Runtime: {elapsed:.3f}s | Peak Python RAM: {peak_mib:.1f} MiB")
    print(f"TP={metrics.tp:,}  FP={metrics.fp:,}  FN={metrics.fn:,}")
    print(
        f"Precision={metrics.precision:.4f}  Recall={metrics.recall:.4f}  F1={metrics.f1:.4f}"
    )
    print(
        f"Total predicted={metrics.total_predicted:,} (matched A={metrics.matched_a_total:,}) | "
        f"Cardinality={card}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
