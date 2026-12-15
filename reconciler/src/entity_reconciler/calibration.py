"""Out-of-fold cross-validation and claims.json validation for the reconciler."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from math import sqrt

from entity_reconciler.blocking import BlockingConfig, CandidateBlocker
from entity_reconciler.eval import SampleKey, evaluate_matches
from entity_reconciler.scorer import prepare_record, score_prepared_pair

REQUIRED_CLAIMS_KEYS = (
    "expected_precision",
    "expected_recall",
    "expected_f1",
    "how_you_measured",
)


@dataclass(frozen=True)
class KFoldSummary:
    """Mean and spread across k-fold evaluation splits on sample_key."""

    threshold: float
    mean_precision: float
    mean_recall: float
    mean_f1: float
    std_f1: float


def score_candidates_by_a(
    reg_a: Iterable[Mapping[str, str]],
    reg_b: Iterable[Mapping[str, str]],
    min_score: float = 0.80,
    blocking_config: BlockingConfig | None = None,
) -> dict[str, list[tuple[str, float]]]:
    """Score candidate pairs once down to min_score for cross-validation sweeps."""
    rows_b = list(reg_b)
    blocker = CandidateBlocker.build(rows_b, config=blocking_config)
    prepared_b = [
        prepare_record(row, norm_name=blocker.b_norm_names[idx])
        for idx, row in enumerate(rows_b)
    ]

    scored_by_a: dict[str, list[tuple[str, float]]] = {}
    for row_a in reg_a:
        rec_a = prepare_record(row_a)
        if not rec_a.norm_name:
            continue
        hits: list[tuple[str, float]] = []
        for idx in blocker.candidate_indices_for(row_a, norm_name=rec_a.norm_name):
            rec_b = prepared_b[idx]
            if not rec_b.norm_name:
                continue
            sc = score_prepared_pair(rec_a, rec_b, early_exit_below=min_score)
            if sc >= min_score:
                hits.append((rec_b.record_id, sc))
        if hits:
            hits.sort(key=lambda pair: -pair[1])
            scored_by_a[rec_a.record_id] = hits
    return scored_by_a


def evaluate_kfold_cv(
    scored_by_a: Mapping[str, list[tuple[str, float]]],
    sample_key: SampleKey,
    threshold: float,
    n_folds: int = 5,
) -> KFoldSummary:
    """Compute k-fold precision, recall, F1 mean, and F1 standard deviation."""
    sampled_sorted = sorted(sample_key.sampled_a_ids)
    folds = [frozenset(sampled_sorted[i::n_folds]) for i in range(n_folds)]

    precisions: list[float] = []
    recalls: list[float] = []
    f1s: list[float] = []

    for fold_ids in folds:
        fold_key = SampleKey(
            sampled_a_ids=fold_ids,
            true_pairs=frozenset((a, b) for (a, b) in sample_key.true_pairs if a in fold_ids),
        )
        fold_pred = {
            (aid, bid)
            for aid in fold_ids
            for bid, sc in scored_by_a.get(aid, ())
            if sc >= threshold
        }
        metrics = evaluate_matches(fold_pred, fold_key)
        precisions.append(metrics.precision)
        recalls.append(metrics.recall)
        f1s.append(metrics.f1)

    mean_f1 = sum(f1s) / n_folds
    variance = sum((val - mean_f1) ** 2 for val in f1s) / n_folds
    return KFoldSummary(
        threshold=threshold,
        mean_precision=sum(precisions) / n_folds,
        mean_recall=sum(recalls) / n_folds,
        mean_f1=mean_f1,
        std_f1=sqrt(variance),
    )


def validate_claims_payload(payload: Mapping[str, object]) -> tuple[str, ...]:
    """Validate reconciler claims.json structure and metric bounds."""
    errors: list[str] = []
    for key in REQUIRED_CLAIMS_KEYS:
        if key not in payload:
            errors.append(f"missing required field {key!r}")

    for num_key in ("expected_precision", "expected_recall", "expected_f1"):
        if num_key not in payload:
            continue
        val = payload[num_key]
        if not isinstance(val, (int, float)) or isinstance(val, bool):
            errors.append(f"{num_key} must be a number, got {val!r}")
        elif not (0.0 <= float(val) <= 1.0):
            errors.append(f"{num_key}={val} is outside [0.0, 1.0]")

    desc = payload.get("how_you_measured")
    if "how_you_measured" in payload and (not isinstance(desc, str) or not desc.strip()):
        errors.append("how_you_measured must be a non-empty string")

    return tuple(errors)
