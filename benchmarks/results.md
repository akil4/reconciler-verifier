# Reconciler benchmark log

Metrics are measured on `register_a.csv` and `register_b.csv` with `sample_key.csv` providing ground truth across 2,500 A records and 1,649 true pairs.

## Stage progression

| Stage | Commit | Runtime | Peak RSS | TP | FP | FN | Precision | Recall | F1 | Total predicted |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `baseline` | Commit 4 | 0.451s | 86.4 MiB | 617 | 32 | 1,032 | 0.9507 | 0.3742 | 0.5370 | 12,563 |
| `naive-fuzzy` | Commit 5 | 172.073s | not captured | 1,334 | 1,348 | 315 | 0.4974 | 0.8090 | 0.6160 | 52,280 |

## Observed findings and defects

### Baseline defects from Commit 4

1. Lowercased exact name matching misses 1,032 of 1,649 true pairs because legal suffix formatting, connectors, spacing, abbreviations, and typos vary between registers.
2. Exact name matching still produces 32 false positives on the sample key when distinct entities share an identical name across conflicting jurisdictions, cities, or incorporation dates, such as `Gautavi Capital Inc` in `US` from 1958 versus `BR` from 2019, and `Belust Imports Fasteners SA` in `Bengaluru` versus `Lille`.

### Naive fuzzy defects from Commit 5

1. Substring suffix replacement in `naive_clean_name` mangles normal words whenever a legal abbreviation appears inside another token. Examples from `register_a.csv` include `Prasavi` turning into `pra vi`, `Corith` turning into `rith`, and `Packaging` turning into `pack ing`.
2. Those broken prefixes merge unrelated companies into huge first-word buckets, such as 356 A rows and 340 B rows under `pra`. Total candidate comparisons reach 5,853,969 pairs, pushing `difflib.SequenceMatcher` to 172.073s and exceeding the 90s limit.
3. Scoring cleaned name similarity alone raises recall to 0.8090 but drops precision to 0.4974 with 1,348 false positives, because distinct companies sharing stems or industry words match across unrelated jurisdictions and dates.
4. First-word blocking also misses 122 of 1,649 true sample pairs when the first token has a typo such as `Yorryer` versus `Yoryer`, `Prakah` versus `Prakash`, or a complete rebrand sharing an address.
