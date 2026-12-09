"""Benchmark Problem A reconciliation stages against sample_key.csv."""

from __future__ import annotations

import argparse
import ctypes
import os
import sys
import tempfile
import time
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
from entity_reconciler.matcher import (  # noqa: E402
    reconcile_first_word_fuzzy,
    reconcile_rapidfuzz,
    reconcile_rare_token_fuzzy,
)
from entity_reconciler.scorer import reconcile_multifield  # noqa: E402


class _ProcessMemoryCounters(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_uint32),
        ("PageFaultCount", ctypes.c_uint32),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def pin_to_single_core() -> bool:
    """Pin the current process to CPU core 0 on Windows or POSIX systems."""
    if os.name == "nt":
        import ctypes.wintypes as wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        kernel32.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
        kernel32.SetProcessAffinityMask.restype = wintypes.BOOL
        handle = kernel32.GetCurrentProcess()
        return bool(kernel32.SetProcessAffinityMask(handle, 1))
    if hasattr(os, "sched_setaffinity"):
        os.sched_setaffinity(0, {0})
        return True
    return False


def get_peak_rss_mib() -> float:
    """Return peak process resident memory in MiB without Python tracing overhead."""
    if os.name == "nt":
        import ctypes.wintypes as wintypes

        counters = _ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(_ProcessMemoryCounters)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        k32_get_mem = kernel32.K32GetProcessMemoryInfo
        k32_get_mem.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(_ProcessMemoryCounters),
            wintypes.DWORD,
        ]
        k32_get_mem.restype = wintypes.BOOL
        handle = kernel32.GetCurrentProcess()
        if k32_get_mem(handle, ctypes.byref(counters), counters.cb):
            return counters.PeakWorkingSetSize / (1024 * 1024)
        return 0.0
    import resource

    max_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform == "darwin":
        return max_rss / (1024 * 1024)
    return max_rss / 1024


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark a reconciler stage.")
    parser.add_argument(
        "--stage",
        choices=(
            "baseline",
            "normalized-first-word",
            "rare-token-blocking",
            "rapidfuzz",
            "multifield",
        ),
        default="baseline",
        help="Reconciler stage to benchmark.",
    )
    parser.add_argument(
        "--single-core",
        action="store_true",
        help="Pin process CPU affinity to core 0 during the benchmark.",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data/raw/problem_a"),
        help="Directory holding register_a.csv, register_b.csv, sample_key.csv, check_format.py.",
    )
    args = parser.parse_args()

    pinned = False
    if args.single_core:
        pinned = pin_to_single_core()

    reg_a_path = args.data_dir / "register_a.csv"
    reg_b_path = args.data_dir / "register_b.csv"
    key_path = args.data_dir / "sample_key.csv"
    checker_path = args.data_dir / "check_format.py"

    t0 = time.perf_counter()
    reg_a = load_register_rows(reg_a_path)
    reg_b = load_register_rows(reg_b_path)
    if args.stage == "baseline":
        pairs = reconcile_exact_baseline(reg_a, reg_b)
    elif args.stage == "normalized-first-word":
        pairs = reconcile_first_word_fuzzy(reg_a, reg_b)
    elif args.stage == "rare-token-blocking":
        pairs = reconcile_rare_token_fuzzy(reg_a, reg_b)
    elif args.stage == "rapidfuzz":
        pairs = reconcile_rapidfuzz(reg_a, reg_b)
    else:
        pairs = reconcile_multifield(reg_a, reg_b)

    with tempfile.TemporaryDirectory() as tmp_dir:
        out_path = Path(tmp_dir) / "matches.csv"
        write_matches_csv(pairs, out_path)
        elapsed = time.perf_counter() - t0
        peak_mib = get_peak_rss_mib()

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

    core_note = "single-core pinned" if pinned else "unpinned"
    print(f"Stage: {args.stage} ({core_note})")
    print(f"Runtime: {elapsed:.3f}s | Peak RSS: {peak_mib:.1f} MiB")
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
