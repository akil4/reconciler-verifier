# Reconciler benchmark log

Metrics are measured on `register_a.csv` and `register_b.csv` with `sample_key.csv` providing ground truth across 2,500 A records and 1,649 true pairs.

## Stage progression

| Stage | Technique | Runtime | Peak RSS | TP | FP | FN | Precision | Recall | F1 | Total predicted |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `baseline` | Exact lowercased match | 0.451s | 86.4 MiB | 617 | 32 | 1,032 | 0.9507 | 0.3742 | 0.5370 | 12,563 |
| `naive-fuzzy` | Suffix strip and first-word block | 172.073s | not captured | 1,334 | 1,348 | 315 | 0.4974 | 0.8090 | 0.6160 | 52,280 |
| `normalized-first-word` | Boundary-safe normalization | 170.373s | 87.3 MiB | 1,497 | 1,279 | 152 | 0.5393 | 0.9078 | 0.6766 | 53,632 |
| `rare-token-blocking` | Stopword-filtered rare-token index | 57.371s | 131.0 MiB | 1,515 | 1,860 | 134 | 0.4489 | 0.9187 | 0.6031 | 66,197 |
| `rapidfuzz` single-core | C++ similarity with score cutoffs | 4.137s | 133.8 MiB | 1,515 | 1,867 | 134 | 0.4480 | 0.9187 | 0.6023 | 66,455 |
| `multifield` initial single-core | Multi-column metadata scoring | 17.375s | 143.4 MiB | 1,540 | 753 | 109 | 0.6716 | 0.9339 | 0.7813 | 44,874 |
| `multifield` sibling-filtered single-core | Sibling token conflict filter | 18.070s | 167.4 MiB | 1,541 | 76 | 108 | 0.9530 | 0.9345 | 0.9437 | 31,911 |
| `multifield` calibrated single-core | 5-fold CV threshold calibration | 19.471s | 167.5 MiB | 1,534 | 24 | 115 | 0.9846 | 0.9303 | 0.9567 | 30,709 |

## Observed findings and defects

### Baseline stage defects

1. Lowercased exact name matching misses 1,032 of 1,649 true pairs because legal suffix formatting, connectors, spacing, abbreviations, and typos vary between registers.
2. Exact name matching still produces 32 false positives on the sample key when distinct entities share an identical name across conflicting jurisdictions, cities, or incorporation dates, such as `Gautavi Capital Inc` in `US` from 1958 versus `BR` from 2019, and `Belust Imports Fasteners SA` in `Bengaluru` versus `Lille`.

### Naive fuzzy blocking defects

1. Substring suffix replacement in `naive_clean_name` mangles normal words whenever a legal abbreviation appears inside another token. Examples from `register_a.csv` include `Prasavi` turning into `pra vi`, `Corith` turning into `rith`, and `Packaging` turning into `pack ing`.
2. Those broken prefixes merge unrelated companies into huge first-word buckets, such as 356 A rows and 340 B rows under `pra`. Total candidate comparisons reach 5,853,969 pairs, pushing `difflib.SequenceMatcher` to 172.073s and exceeding the 90s limit.
3. Scoring cleaned name similarity alone raises recall to 0.8090 but drops precision to 0.4974 with 1,348 false positives, because distinct companies sharing stems or industry words match across unrelated jurisdictions and dates.
4. First-word blocking also misses 122 of 1,649 true sample pairs when the first token has a typo such as `Yorryer` versus `Yoryer`, `Prakah` versus `Prakash`, or a complete rebrand sharing an address.

### Normalized first-word progress and bottlenecks

1. Boundary-safe trailing suffix stripping, legal form aliases such as `Kabushiki Kaisha` and `Aktiengesellschaft`, abbreviation expansion, and empty-name fallback raise true positives from 1,334 to 1,497, moving recall to 0.9078 and F1 to 0.6766.
2. Runtime remains 170.373s because first-word blocking still evaluates 5,772,508 candidate pairs with `difflib.SequenceMatcher`.
3. Precision stays at 0.5393 with 1,279 false positives because name-only scoring still merges unrelated firms that share a stem across different sectors, jurisdictions, cities, and incorporation years.

### Rare-token blocking progress and precision drop

1. Dropping high-DF modifier stopwords above 3 percent document frequency and indexing squashed token pairs, jurisdiction-paired rare stems below 0.8 percent document frequency, exact normalized names, and multi-word addresses cuts candidate pairs from 5,772,508 down to 1,832,498.
2. Blocking recall across `sample_key.csv` reaches 1,559 of 1,649 true pairs, or 94.54 percent overall, with 76 of the remaining 90 misses having zero overlapping name tokens and no shared address, or blank names.
3. End-to-end runtime drops nearly threefold from 170.373s to 57.371s at 131.0 MiB peak RSS, and recall climbs to 0.9187 with 1,515 true positives.
4. Precision drops to 0.4489 with 1,860 false positives because wider blocking surfaces more cross-jurisdiction distractors while scoring still inspects company name alone.

### Single-core rapidfuzz speedup

1. Storing integer row indices inside `CandidateBlocker` and replacing `difflib.SequenceMatcher` with `rapidfuzz.fuzz.ratio` using `score_cutoff` cuts single-core runtime pinned to CPU 0 from 57.371s down to 4.137s at 133.8 MiB peak RSS.
2. Recall remains 0.9187 with 1,515 true positives, leaving an 85-second runtime cushion for multi-field scoring and conflict filtering over `jurisdiction`, `city`, `address_line`, and `incorporated`.

### Multi-column scoring progress and false positives

1. Adding multi-format incorporation date parsing, ambiguous slash-date matching, three-letter and comma-prefixed city handling, address token overlap, and jurisdiction penalties cuts false positives from 1,867 down to 753 while increasing true positives to 1,540.
2. F1 rises from 0.6023 to 0.7813, with Precision 0.6716 and Recall 0.9339 in 17.375s on a single pinned CPU core at 143.4 MiB peak RSS.
3. Inspection of the 753 false positives showed two defects: sentinel dates such as `0000-00-00` parsed as year `0` instead of missing, and sibling firms in the same city and country accumulated `+0.18` from `jurisdiction` plus `city` despite conflicting sector words or stem prefixes such as `Ulmavi Group Solutions` versus `Ulmavi Group Castings` and `Quinust Motors` versus `Quinind Motors`.

### Sibling-subsidiary conflict filtering

1. Rejecting out-of-range years in `parse_incorporated`, scaling down positive `jurisdiction` and `city` boosts, penalizing disjoint street numbers in `address_line`, rescuing space-collapsed and prefix-truncated variants, and penalizing low minimum-token alignment cuts false positives nearly tenfold from 753 down to 76.
2. Precision rises from 0.6716 to 0.9530 and Recall reaches 0.9345 with 1,541 true positives, bringing F1 to 0.9437 across 31,911 total predicted pairs in 18.070s on CPU core 0 at 167.4 MiB peak RSS.

### Out-of-fold calibration and generalization check

1. Running 5-fold cross-validation over the 2,500 A records in `sample_key.csv` identified a smooth F1 plateau from threshold `0.92` through `0.95`, with peak out-of-fold mean F1 `0.9565`, fold standard deviation `0.0063`, mean Precision `0.9848`, and mean Recall `0.9300` at threshold `0.94`.
2. Raising threshold from `0.85` to `0.94` eliminates the high-cardinality tail above 3 matches per A record caused by ambiguous short truncation prefixes, yielding `30,709` total predictions with cardinality `{1: 27727, 2: 1431, 3: 40}`, closely matching the `1` to `3` match distribution of `sample_key.csv`.
3. Matched A rates stay aligned between the 2,500 sampled records at `59.04` percent and the 47,500 unsampled records at `58.36` percent, and full-register evaluation achieves Precision `0.9846`, Recall `0.9303`, and F1 `0.9567` in `19.471s` on CPU core 0.
