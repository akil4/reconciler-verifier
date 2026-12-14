"""Compatibility wrapper selecting rapidfuzz C++ kernels with stdlib fallback."""

from __future__ import annotations

from difflib import SequenceMatcher


class PurePythonFuzz:
    """Drop-in stdlib fallback implementing rapidfuzz ratios on a 0 to 100 scale."""

    @staticmethod
    def ratio(a: str, b: str, *, score_cutoff: float | None = None) -> float:
        score = SequenceMatcher(None, a, b).ratio() * 100.0
        if score_cutoff is not None and score < score_cutoff:
            return 0.0
        return score

    @staticmethod
    def token_sort_ratio(a: str, b: str, *, score_cutoff: float | None = None) -> float:
        sa = " ".join(sorted(a.split()))
        sb = " ".join(sorted(b.split()))
        return PurePythonFuzz.ratio(sa, sb, score_cutoff=score_cutoff)

    @staticmethod
    def token_set_ratio(a: str, b: str, *, score_cutoff: float | None = None) -> float:
        tokens_a = set(a.split())
        tokens_b = set(b.split())
        common = sorted(tokens_a & tokens_b)
        diff_a = sorted(tokens_a - tokens_b)
        diff_b = sorted(tokens_b - tokens_a)
        base = " ".join(common)
        comb_a = " ".join(common + diff_a).strip()
        comb_b = " ".join(common + diff_b).strip()
        best = max(
            PurePythonFuzz.ratio(base, comb_a),
            PurePythonFuzz.ratio(base, comb_b),
            PurePythonFuzz.ratio(comb_a, comb_b),
        )
        if score_cutoff is not None and best < score_cutoff:
            return 0.0
        return best


try:
    from rapidfuzz import fuzz as fuzz
except ImportError:  # pragma: no cover - exercised only without rapidfuzz installed
    fuzz = PurePythonFuzz  # type: ignore[assignment]
