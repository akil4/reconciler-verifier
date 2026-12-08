# Reconciler benchmark log

Metrics are measured on `register_a.csv` and `register_b.csv` with `sample_key.csv` providing ground truth across 2,500 A records and 1,649 true pairs.

## Stage progression

| Stage | Commit | Runtime | Peak Python RAM | TP | FP | FN | Precision | Recall | F1 | Total predicted |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `baseline` | Commit 4 | 1.816s | 62.7 MiB | 617 | 32 | 1,032 | 0.9507 | 0.3742 | 0.5370 | 12,563 |

## Baseline error notes

1. Lowercased exact name matching misses 1,032 of 1,649 true pairs because legal suffix formatting, connectors, spacing, abbreviations, and typos vary between registers.
2. Exact name matching still produces 32 false positives on the sample key. Inspection shows distinct entities sharing an identical name across conflicting jurisdictions, cities, or incorporation dates, such as `Gautavi Capital Inc` in `US` from 1958 versus `BR` from 2019, and `Belust Imports Fasteners SA` in `Bengaluru` versus `Lille`.
