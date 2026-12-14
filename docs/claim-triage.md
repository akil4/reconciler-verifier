# Problem B claim triage

Audited 30 claims from `claims.json` before primary-source lookup.

## Source tier breakdown

* Primary official stated sources: 24
* Secondary or NGO stated sources: 2
* Unverifiable or anonymous stated sources: 4

## Cross-claim tensions to verify

* `c-01` and `c-19`: BBNJ entry-into-force lag versus date check
* `c-02` and `c-21`: WTO member count tension, 164 versus 166
* `c-03` and `c-14`: Sweden NATO accession year, 2023 versus 2024
* `c-07` and `c-16`: Tonga TPNW status cross-check

## Per-claim verification queue

| Claim | `as_of` | Stated tier | Target authority | Risk flags |
| :--- | :--- | :--- | :--- | :--- |
| `c-01` | 2026-12-04 | `primary_official` | UN Treaty Collection | temporal_snapshot, numeric_or_date_precision |
| `c-02` | 2026-12-04 | `primary_official` | WTO Members and Observers | temporal_snapshot, numeric_or_date_precision |
| `c-03` | 2026-12-04 | `primary_official` | NATO Member Countries | numeric_or_date_precision |
| `c-04` | 2026-12-04 | `secondary_or_ngo` | Official Primary Record | secondary_source_trap, anonymous_or_private_claim, temporal_snapshot |
| `c-05` | 2026-12-04 | `primary_official` | UN Treaty Collection | temporal_snapshot, numeric_or_date_precision |
| `c-06` | 2026-12-04 | `primary_official` | NATO Member Countries | numeric_or_date_precision |
| `c-07` | 2026-12-04 | `secondary_or_ngo` | UN Treaty Collection | secondary_source_trap, numeric_or_date_precision |
| `c-08` | 2026-12-04 | `primary_official` | UN Treaty Collection | temporal_snapshot, numeric_or_date_precision |
| `c-09` | 2026-12-04 | `primary_official` | UN Treaty Collection | temporal_snapshot, numeric_or_date_precision |
| `c-10` | 2026-12-04 | `primary_official` | UN Treaty Collection | temporal_snapshot, numeric_or_date_precision |
| `c-11` | 2026-12-04 | `primary_official` | WTO Members and Observers | numeric_or_date_precision |
| `c-12` | 2026-12-04 | `unverifiable_or_anonymous` | WTO Members and Observers | anonymous_or_private_claim, temporal_snapshot |
| `c-13` | 2026-12-04 | `primary_official` | UN Treaty Collection | temporal_snapshot, numeric_or_date_precision |
| `c-14` | 2026-12-04 | `primary_official` | NATO Member Countries | numeric_or_date_precision |
| `c-15` | 2026-12-04 | `primary_official` | UN Treaty Collection | temporal_snapshot, numeric_or_date_precision |
| `c-16` | 2026-12-04 | `primary_official` | UN Treaty Collection | numeric_or_date_precision |
| `c-17` | 2026-12-04 | `primary_official` | UN Treaty Collection | temporal_snapshot, numeric_or_date_precision |
| `c-18` | 2026-12-04 | `primary_official` | UN Secretariat Budget Docs | numeric_or_date_precision |
| `c-19` | 2026-12-04 | `primary_official` | UN Treaty Collection / BBNJ Text | numeric_or_date_precision |
| `c-20` | 2026-12-04 | `primary_official` | UN Treaty Collection | numeric_or_date_precision |
| `c-21` | 2026-12-04 | `primary_official` | WTO Members and Observers | numeric_or_date_precision |
| `c-22` | 2026-12-04 | `primary_official` | UN Treaty Collection | temporal_snapshot, numeric_or_date_precision |
| `c-23` | 2026-12-04 | `unverifiable_or_anonymous` | IAEA Board of Governors Public Records | anonymous_or_private_claim, temporal_snapshot |
| `c-24` | 2026-12-04 | `primary_official` | UN Treaty Collection | temporal_snapshot, numeric_or_date_precision |
| `c-25` | 2026-12-04 | `primary_official` | NATO Member Countries | numeric_or_date_precision |
| `c-26` | 2026-12-04 | `primary_official` | UN Treaty Collection | temporal_snapshot, numeric_or_date_precision |
| `c-27` | 2026-12-04 | `unverifiable_or_anonymous` | UN Treaty Collection | anonymous_or_private_claim, temporal_snapshot, numeric_or_date_precision |
| `c-28` | 2026-12-04 | `primary_official` | UN Treaty Collection | temporal_snapshot, numeric_or_date_precision |
| `c-29` | 2026-12-04 | `unverifiable_or_anonymous` | UN Treaty Collection / BBNJ Text | anonymous_or_private_claim |
| `c-30` | 2026-12-04 | `primary_official` | NATO Member Countries | numeric_or_date_precision |
