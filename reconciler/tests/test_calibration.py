from __future__ import annotations

import json
from pathlib import Path

from entity_reconciler.calibration import (
    evaluate_kfold_cv,
    validate_claims_payload,
)
from entity_reconciler.eval import SampleKey
from entity_reconciler.scorer import ScoringWeights


def test_default_scoring_threshold_is_calibrated() -> None:
    assert ScoringWeights().threshold == 0.94


def test_evaluate_kfold_cv_computes_out_of_fold_mean_and_std() -> None:
    sampled_ids = [f"A{i:06d}" for i in range(10)]
    sample_key = SampleKey(
        sampled_a_ids=frozenset(sampled_ids),
        true_pairs=frozenset({(f"A{i:06d}", f"B{i:06d}") for i in range(6)}),
    )
    scored_by_a = {f"A{i:06d}": [(f"B{i:06d}", 0.96)] for i in range(6)}
    scored_by_a["A000006"] = [("B000099", 0.91)]  # Rejected at 0.94

    result = evaluate_kfold_cv(scored_by_a, sample_key, threshold=0.94, n_folds=5)
    assert result.mean_precision == 1.0
    assert result.mean_recall == 1.0
    assert result.mean_f1 == 1.0
    assert result.std_f1 == 0.0


def test_validate_claims_payload_enforces_schema_and_ranges(tmp_path: Path) -> None:
    good = {
        "expected_precision": 0.9848,
        "expected_recall": 0.9300,
        "expected_f1": 0.9565,
        "how_you_measured": "Evaluated with 5-fold cross-validation over sample_key.csv.",
    }
    assert validate_claims_payload(good) == ()

    bad = {"expected_precision": 1.2, "expected_recall": 0.5, "expected_f1": 0.5}
    errors = validate_claims_payload(bad)
    assert any("how_you_measured" in e for e in errors)
    assert any("expected_precision" in e for e in errors)

    claims_file = tmp_path / "claims.json"
    claims_file.write_text(json.dumps(good), encoding="utf-8")
    loaded = json.loads(claims_file.read_text(encoding="utf-8"))
    assert validate_claims_payload(loaded) == ()
