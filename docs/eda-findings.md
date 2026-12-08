# Register exploratory data analysis

Summary of schema completeness, formatting variation, and ground-truth cardinality measured across `register_a.csv`, `register_b.csv`, and `sample_key.csv` using `scripts/eda_registers.py`.

## Dataset size and column missingness

Both `register_a.csv` and `register_b.csv` contain 50,000 rows across 7 columns. Empty `name` values appear in 313 rows of `register_a.csv`, or 0.6 percent, and in 327 rows of `register_b.csv`, or 0.7 percent.

| Column | Empty in register_a | Empty in register_b |
| :--- | :--- | :--- |
| `record_id` | 0, 0.0% | 0, 0.0% |
| `name` | 313, 0.6% | 327, 0.7% |
| `jurisdiction` | 4,143, 8.3% | 4,076, 8.2% |
| `city` | 11,114, 22.2% | 11,114, 22.2% |
| `address_line` | 27,388, 54.8% | 27,511, 55.0% |
| `incorporated` | 18,900, 37.8% | 18,819, 37.6% |
| `registry_ref` | 35,935, 71.9% | 36,139, 72.3% |

Placeholder null strings also appear inside `incorporated`. Register A contains 76 `-` entries and 51 `N/A` entries, and Register B contains 76 `N/A` entries and 76 `-` entries.

## Sample key match cardinality

`sample_key.csv` contains 2,569 data rows covering 2,500 unique `a_record_id` values and 1,647 unique `b_record_id` values. Unmatched records appear explicitly with an empty `b_record_id`.

* Zero matches on A: 920 records, or 36.8 percent
* One match on A: 1,514 records
* Two matches on A: 63 records
* Three matches on A: 3 records
* Total true positive pairs: 1,649 pairs
* B records matched by two A records: 2 records

Sampled and unsampled `register_a.csv` records show almost identical empty-jurisdiction rates, at 8.28 percent versus 8.29 percent. This suggests uniform sampling rather than jurisdiction-filtered sampling, though tuning purely against `sample_key.csv` still risks overfitting to frequent name stems.

## Observed field noise and matching traps

Across the 1,649 true matched pairs in `sample_key.csv`, raw string equality misses most links.

* **Name variation.** Only 270 pairs share an identical raw `name`, and 545 match under simple lowercasing. Observed edits include legal suffix variants such as `Private Limited` versus `Pvt Limited`, `S.A` versus `SA`, and `P.L.C.` versus `PLC`, connector swaps between `and` and `&`, abbreviations such as `Intl.` for `International` and `Engg.` for `Engineering` and `O/S` for `Overseas`, double spaces, and character typos such as `Infrastruucture` or `NationalF inance`.
* **Jurisdiction agreement.** Both fields are present in 1,405 matched pairs, and all 1,405 agree.
* **City abbreviations.** Both `city` values are present in 974 matched pairs, and 169 differ under case-insensitive equality. Those differences include three-letter city codes such as `Singapore` versus `SIN`, `Sharjah` versus `SHA`, `Belo Horizonte` versus `BEL`, `Abu Dhabi` versus `ABU`, `Edinburgh` versus `EDI`, and `Rotterdam` versus `ROT`.
* **Incorporation date formats.** Both dates are present in 634 matched pairs, yet only 126 match as raw strings. Registers mix `YYYY-MM-DD`, `DD/MM/YYYY`, `MM/DD/YYYY`, `D Mon YYYY`, year-only strings, `-`, and `N/A`. Some matched pairs swap day and month formatting, such as `08/06/1986` versus `06/08/1986`.
* **Registry reference behavior.** Both `registry_ref` fields are present in 142 matched pairs, and all 142 share the numeric suffix after the `A` or `B` prefix. Because the problem specification states that `registry_ref` differs between files and is usually empty, the matching scorer must not rely on `registry_ref` suffix equality to generalize to unseen data.
* **High-frequency token buckets.** Tokens such as `ltd`, `co`, `limited`, `pte`, `group`, `allied`, `united`, `global`, `imports`, `exports`, and `national` each appear in 3,000 to 10,220 rows per file. First-word or naive token blocking on common modifiers creates large candidate sets and false positives across sibling companies that share a stem word in different jurisdictions.

## Implications for the matching pipeline

1. **No strict one-to-one assumption.** Enforcing strict one-to-one assignment would discard 69 true matches in `sample_key.csv` alone.
2. **Boundary-safe normalization.** Legal suffix and punctuation cleanup must operate on tokenized boundaries and keep fallback tokens when a name consists mostly of common words.
3. **Stopword-aware candidate blocking.** Blocking keys must exclude high-document-frequency legal and generic modifier tokens to prevent candidate explosion.
4. **Conflict-aware multi-field scoring.** Sparse location and date fields should stay neutral when empty, parse across ambiguous numeric date orders, and penalize clear mismatches across sibling companies.
