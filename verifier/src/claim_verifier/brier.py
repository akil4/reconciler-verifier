"""Three-class Brier score calculations and calibration summaries for Problem B."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

VERDICTS = ("supported", "contradicted", "unverifiable")


@dataclass(frozen=True)
class ExpectedScoreSummary:
    """Calibrated accuracy and Brier expectations over a set of answers."""

    count: int
    expected_correct: float
    expected_brier: float
    high_confidence_count: int
    verdict_counts: dict[str, int]


def verdict_probabilities(verdict: str, confidence: float) -> dict[str, float]:
    """Convert a chosen verdict and confidence c into a 3-class distribution."""
    if verdict not in VERDICTS:
        raise ValueError(f"Unsupported verdict {verdict!r}; expected one of {VERDICTS}")
    if isinstance(confidence, bool) or not (0.34 <= confidence <= 1.0):
        raise ValueError(f"Confidence {confidence!r} must be within [0.34, 1.0]")

    remainder = (1.0 - confidence) / 2.0
    return {v: (confidence if v == verdict else remainder) for v in VERDICTS}


def brier_score(chosen_verdict: str, confidence: float, true_verdict: str) -> float:
    """Compute exact 3-class Brier score against the ground-truth verdict."""
    if true_verdict not in VERDICTS:
        raise ValueError(f"Unsupported true_verdict {true_verdict!r}")
    probs = verdict_probabilities(chosen_verdict, confidence)
    return sum((probs[v] - (1.0 if v == true_verdict else 0.0)) ** 2 for v in VERDICTS)


def expected_brier_if_calibrated(confidence: float) -> float:
    """Return expected Brier score for a well-calibrated forecast at confidence c."""
    if isinstance(confidence, bool) or not (0.34 <= confidence <= 1.0):
        raise ValueError(f"Confidence {confidence!r} must be within [0.34, 1.0]")
    b_right = (confidence - 1.0) ** 2 + 2.0 * (((1.0 - confidence) / 2.0) ** 2)
    b_wrong = confidence**2 + (((1.0 - confidence) / 2.0) - 1.0) ** 2 + (
        ((1.0 - confidence) / 2.0) ** 2
    )
    return confidence * b_right + (1.0 - confidence) * b_wrong


def summarize_expected_score(answers: Iterable[Mapping[str, object]]) -> ExpectedScoreSummary:
    """Summarize expected correct count, expected Brier, and verdict counts."""
    entries = list(answers)
    if not entries:
        return ExpectedScoreSummary(
            count=0,
            expected_correct=0.0,
            expected_brier=0.0,
            high_confidence_count=0,
            verdict_counts={},
        )

    confidences: list[float] = []
    verdict_counts: Counter[str] = Counter()
    high_conf = 0
    for entry in entries:
        verdict = str(entry["verdict"])
        conf = float(entry["confidence"])  # type: ignore[arg-type]
        confidences.append(conf)
        verdict_counts[verdict] += 1
        if conf >= 0.9:
            high_conf += 1

    exp_correct = sum(confidences)
    exp_brier = sum(expected_brier_if_calibrated(c) for c in confidences) / len(confidences)
    return ExpectedScoreSummary(
        count=len(entries),
        expected_correct=exp_correct,
        expected_brier=exp_brier,
        high_confidence_count=high_conf,
        verdict_counts=dict(verdict_counts),
    )
