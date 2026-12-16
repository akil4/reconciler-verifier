# Reconciler and verifier

Offline single-core entity reconciliation across two 50,000-row company registries paired with primary-source claim verification and 3-class Brier probability calibration. Raw input CSV and claim snapshot files live under `data/raw/` and stay untracked, while all library code, tests, benchmark logs, calibrated outputs, and offline Linux wheels live in this repository.

## Repository layout

* [`reconciler/`](reconciler/SETUP.md) holds the `entity_reconciler` package, offline `run.sh` wrapper, `rapidfuzz` Linux wheels, and `claims.json`.
* [`verifier/`](verifier/claims_check.json) holds the `claim_verifier` package, verified `answers.json`, and calibrated `claims_check.json`.
* [`scripts/`](scripts/benchmark_reconciler.py) provides standalone scripts for EDA, stage benchmarking, 5-fold cross-validation, and claim triage.
* [`docs/`](docs/eda-findings.md) and [`benchmarks/`](benchmarks/results.md) record register missingness audits, claim triage queues, and per-stage benchmark numbers.

## Entity reconciler architecture

Resolving two 50,000-row CSVs avoids 2.5 billion brute-force comparisons by normalizing names at word boundaries, blocking through an integer-indexed multi-key map, and scoring multi-column agreement with sibling conflict penalties on a single CPU core.

### Text normalization and sparse field parsing

* `entity_reconciler.normalize` applies NFKD ASCII folding, expands ampersands and `o/s`, expands abbreviations listed in `TOKEN_ABBREVIATIONS`, and strips trailing legal forms in `LEGAL_TAIL_TOKENS` at token boundaries while falling back to the unstripped tokens if stripping empties the string.
* `entity_reconciler.fields` parses incorporation dates for years 1800 through 2100 across ISO, month-name, year-only, and ambiguous `DD/MM/YYYY` or `MM/DD/YYYY` slash strings, strips comma prefixes on cities, matches 3-letter city codes such as `SIN` and `ROT`, and extracts normalized street tokens and numbers from `address_line`.

### Stopword-filtered candidate blocking

`CandidateBlocker` builds an inverted index of integer `register_b` offsets across four key types bounded by `BlockingConfig` defaults:

* Pairwise 4-character repeat-squashed prefixes formed from up to 4 non-stopword tokens, where stopwords are tokens appearing in more than 3 percent of register B rows with a floor of 25 rows.
* Jurisdiction-paired and global repeat-squashed rare tokens at or below 0.8 percent document frequency with a floor of 15 rows.
* Exact normalized company names.
* Normalized multi-word `address_line` keys containing at least two alphanumeric tokens.

Lookup skips any index bucket exceeding `max_bucket_size` 220 entries, eliminating generic-word bucket blowup while preserving multi-match recall.

### Weighted scoring and sibling filtering

`score_prepared_pair` blends `rapidfuzz.fuzz` similarity over normalized names, token-sorted names, space-collapsed forms, and prefix truncations at least 8 characters long, then adjusts for `jurisdiction`, `city`, street-number alignment on `address_line`, and `incorporated` dates. Empty fields remain neutral, and missing `rapidfuzz` installations fall back automatically to `PurePythonFuzz` via stdlib `SequenceMatcher`. For candidate pairs above the early-exit floor whose names differ, `_min_token_alignment` computes the weakest best token match across distinctive tokens and penalizes pairs below `0.72` by `0.25 * (1 - min_tok)` so shared parent names such as `Ulmavi Group Solutions` versus `Ulmavi Group Castings` do not clear the `0.94` decision threshold.

### Offline single-core execution

[`reconciler/run.sh`](reconciler/run.sh) runs offline from any working directory with LF line endings, pins `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, `NUMEXPR_NUM_THREADS`, and `VECLIB_MAXIMUM_THREADS` to `1`, sets `PYTHONUTF8=1`, installs or extracts bundled `rapidfuzz` `3.13.0` Linux `x86_64` wheels for Python 3.11, 3.12, or 3.13, and writes headerless `matches.csv` output via `entity_reconciler.scorer`.

```bash
./reconciler/run.sh path/to/register_a.csv path/to/register_b.csv matches.csv
```

## Reconciler benchmark progression

Each pipeline stage was evaluated with [`scripts/benchmark_reconciler.py`](scripts/benchmark_reconciler.py) against `sample_key.csv` covering 2,500 sampled A records and 1,649 true pairs out of the full 50,000 by 50,000 run.

| Stage | Technique | Runtime | Peak RSS | TP | FP | FN | Precision | Recall | F1 | Total predicted |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `baseline` | Lowercased exact name match | 0.451s | 86.4 MiB | 617 | 32 | 1,032 | 0.9507 | 0.3742 | 0.5370 | 12,563 |
| `naive-fuzzy` | Suffix strip and first-word block | 172.073s | not captured | 1,334 | 1,348 | 315 | 0.4974 | 0.8090 | 0.6160 | 52,280 |
| `normalized-first-word` | Boundary-safe normalization | 170.373s | 87.3 MiB | 1,497 | 1,279 | 152 | 0.5393 | 0.9078 | 0.6766 | 53,632 |
| `rare-token-blocking` | Stopword-filtered multi-key index | 57.371s | 131.0 MiB | 1,515 | 1,860 | 134 | 0.4489 | 0.9187 | 0.6031 | 66,197 |
| `rapidfuzz` single-core | C++ edit distance with cutoffs | 4.137s | 133.8 MiB | 1,515 | 1,867 | 134 | 0.4480 | 0.9187 | 0.6023 | 66,455 |
| `multifield` initial single-core | Multi-column metadata scoring | 17.375s | 143.4 MiB | 1,540 | 753 | 109 | 0.6716 | 0.9339 | 0.7813 | 44,874 |
| `multifield` sibling-filtered single-core | Minimum-token conflict penalty | 18.070s | 167.4 MiB | 1,541 | 76 | 108 | 0.9530 | 0.9345 | 0.9437 | 31,911 |
| `multifield` calibrated single-core | 5-fold CV threshold tuning | 19.471s | 167.5 MiB | 1,534 | 24 | 115 | 0.9846 | 0.9303 | 0.9567 | 30,709 |

Re-running `scripts/benchmark_reconciler.py --stage multifield --single-core` on current code pinned to CPU core 0 finishes in `18.868s` at `168.1 MiB` peak RSS with identical counts, outputting `30,709` pairs across `29,198` matched A records and match cardinalities `{1: 27727, 2: 1431, 3: 40}`. Across 5-fold cross-validation in [`reconciler/claims.json`](reconciler/claims.json), threshold `0.94` yields out-of-fold mean precision `0.9848`, mean recall `0.9300`, and mean F1 `0.9565` with fold standard deviation `0.0063`, while matched A proportions stay close at `59.04` percent on the 2,500 sampled rows and `58.36` percent on the 47,500 unsampled rows.

## Reconciler error analysis

Inspecting the final `115` false negatives and `24` false positives on `sample_key.csv` explains where accuracy hits its limits.

* Ten false negatives have a blank or placeholder company name on at least one side, so the name-gated scorer skips them intentionally rather than linking on sparse metadata alone.
* Sixty-eight false negatives share zero normalized name tokens and no shared multi-word address, representing full corporate rebrands or heavy multi-token corruption where blocking has no key to propose.
* Fourteen false negatives share at least one normalized name token but fall outside stopword-filtered rare buckets or exceed `max_bucket_size`.
* Twenty-three false negatives pass candidate blocking and score below `0.94`, typically from severe truncation such as `Loresh  Textiles KK` versus `Loresh Te` at score `0.920`, dropped sector tokens such as `Vikryer Overseas` versus `Vikryer Overseas Steel Pte. Ltd.` at score `0.920`, merged legal tokens such as `WENODA  POWER PTE LIMITED` versus `Wenoda Power PteLtd` at score `0.880`, or abbreviated words paired with typos such as `Praszon National Cheem. Corporation` versus `Praszon National Chemicals Corporation` at score `0.915`.
* The `24` false positives occur when two distinct companies have near-identical stems inside the same city or jurisdiction and empty metadata on one side gives no conflicting signal to deduct points, such as `Hirayx Steel LTD` with `GB`, `Birmingham`, and `09/01/1999` matched to `HIRAYX STEEL LIMITED` with empty `jurisdiction`, `city`, and `incorporated` at score `1.000`, or `Bharwan Allied Glass Pte Ltd` matched to `BHARAN ALLIED GLASS PTE LTD` in `SG` and `Singapore` at score `1.044`.
* Matched pairs in `sample_key.csv` that include both `registry_ref` fields always share numeric suffixes across A and B, yet the scorer ignores `registry_ref` completely because that column is missing on more than 71 percent of rows and schema assumptions allow mismatched identifiers across independent register exports.

## Claim verifier architecture and calibration

[`verifier/`](verifier/answers.json) handles pre-lookup claim auditing, 3-class Brier calibration math, and artifact format checks across all 30 claims anchored at `as_of` `2026-12-04`.

* `claim_verifier.triage` parses strict `YYYY-MM-DD` `as_of` dates, groups stated sources into `24` `primary_official`, `2` `secondary_or_ngo`, and `4` `unverifiable_or_anonymous` items, routes each claim to its primary treaty depositary or international body, and flags cross-claim conflicts on WTO counts, NATO accessions, BBNJ timelines, and TPNW ratifications.
* `claim_verifier.brier` evaluates the symmetric 3-class distribution placing probability `c` on the chosen verdict and `(1 - c) / 2` on each remaining class, so a calibrated confidence matches true probability `q`.
* `claim_verifier.validate` validates [`verifier/answers.json`](verifier/answers.json) and [`verifier/claims_check.json`](verifier/claims_check.json) standalone or paired with an input `claims.json` snapshot.

### Verification results and calibration risks

All `30` claims in [`verifier/answers.json`](verifier/answers.json) are settled with `13` `supported`, `12` `contradicted`, and `5` `unverifiable` verdicts, with `24` answers at confidence `0.9` or higher. Under the 3-class calibration assumption recorded in [`verifier/claims_check.json`](verifier/claims_check.json), summed confidences give `27.87` expected correct answers out of `30` and expected Brier score `0.1267`.

Several calibration boundaries dominate residual Brier risk:

* Five `contradicted` treaty claims check signatory versus state party confusion across UNTC, UNODA, and ICC ASP portals, while `c-04` separates documented ICC depositary actions on Hungary from an unverified internal legal assessment reported in press accounts.
* Budget-table claim `c-18` is marked `supported` at reduced confidence `0.84` because staffing counts in UN document `A/81/6` reflect approved and proposed tables alongside resolution `80/242` effective 1 June 2026 and carry revision risk near `2026-12-04`.
* Procedural claim `c-29` stays `unverifiable` at confidence `0.72` because UN BBNJ conference reports `A/CONF.232/2022/4` and `A/CONF.232/2023/5` document informal informals, small groups, and an open-ended informal working group with no formal drafting committee or closed-session tally, leaving boundary uncertainty against `contradicted`.
* Restricted or informally circulated items `c-12`, `c-23`, and `c-27` remain `unverifiable` with conservative confidences between `0.78` and `0.84` in case later derestricted annexes publish an explicit refutation before `2026-12-04`.

## Running checks and tools

Install development dependencies in a virtual environment to run linting, unit tests, and artifact validation.

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
ruff check .
pytest -v
```

Run the CLI validators directly on generated outputs or committed artifacts, adding `--sample-key` or `--claims` when raw evaluation files are available locally under `data/raw/`.

```bash
PYTHONPATH=reconciler/src python -m entity_reconciler.eval --matches matches.csv --format-only
PYTHONPATH=reconciler/src python -m entity_reconciler.eval --matches matches.csv --sample-key data/raw/registers/sample_key.csv
PYTHONPATH=verifier/src python -m claim_verifier.validate --answers verifier/answers.json --claims-check verifier/claims_check.json
```

## License

All source code, documentation, benchmark logs, and verification outputs in this repository are distributed under the MIT License in [LICENSE](LICENSE). Bundled offline `RapidFuzz` `3.13.0` Linux wheels under `reconciler/wheels/` retain their upstream MIT notices in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
