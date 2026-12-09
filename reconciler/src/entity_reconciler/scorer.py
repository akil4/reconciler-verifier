"""Weighted multi-column similarity scorer for candidate company pairs."""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from rapidfuzz import fuzz

from entity_reconciler.baseline import load_register_rows, write_matches_csv
from entity_reconciler.blocking import BlockingConfig, CandidateBlocker
from entity_reconciler.fields import (
    ParsedDate,
    cities_match,
    compare_incorporated,
    normalize_address,
    normalize_city,
    parse_incorporated,
)
from entity_reconciler.normalize import normalize_company_name


@dataclass(frozen=True)
class PreparedRecord:
    """Pre-normalized fields for fast candidate pair scoring."""

    record_id: str
    norm_name: str
    jurisdiction: str
    city: str
    address: str
    incorporated: ParsedDate | None


@dataclass(frozen=True)
class ScoringWeights:
    """Weights and threshold for multi-column company matching."""

    threshold: float = 0.85
    jur_match: float = 0.10
    jur_mismatch: float = -0.35
    city_match: float = 0.08
    city_mismatch: float = -0.12
    addr_exact: float = 0.16
    addr_high: float = 0.10
    addr_low: float = -0.08
    date_exact: float = 0.15
    date_year: float = 0.07
    date_mismatch: float = -0.25


def prepare_record(row: Mapping[str, str], norm_name: str | None = None) -> PreparedRecord:
    """Normalize all fields of one register row."""
    resolved_name = (
        norm_name if norm_name is not None else normalize_company_name(row.get("name", ""))
    )
    return PreparedRecord(
        record_id=row["record_id"].strip(),
        norm_name=resolved_name,
        jurisdiction=row.get("jurisdiction", "").strip().lower(),
        city=normalize_city(row.get("city", "")),
        address=normalize_address(row.get("address_line", "")),
        incorporated=parse_incorporated(row.get("incorporated", "")),
    )


def score_prepared_pair(
    rec_a: PreparedRecord,
    rec_b: PreparedRecord,
    weights: ScoringWeights | None = None,
) -> float:
    """Compute weighted similarity across name, jurisdiction, city, address, and date."""
    if not rec_a.norm_name or not rec_b.norm_name:
        return 0.0

    w = weights or ScoringWeights()
    if rec_a.norm_name == rec_b.norm_name:
        name_sim = 1.0
    else:
        ratio = fuzz.ratio(rec_a.norm_name, rec_b.norm_name) / 100.0
        token_sort = fuzz.token_sort_ratio(rec_a.norm_name, rec_b.norm_name) / 100.0
        name_sim = 0.70 * ratio + 0.30 * token_sort

    score = name_sim

    if rec_a.jurisdiction and rec_b.jurisdiction:
        score += w.jur_match if rec_a.jurisdiction == rec_b.jurisdiction else w.jur_mismatch

    city_cmp = cities_match(rec_a.city, rec_b.city)
    if city_cmp is True:
        score += w.city_match
    elif city_cmp is False:
        score += w.city_mismatch

    if rec_a.address and rec_b.address:
        if rec_a.address == rec_b.address:
            score += w.addr_exact
        else:
            addr_sim = fuzz.token_set_ratio(rec_a.address, rec_b.address) / 100.0
            if addr_sim >= 0.85:
                score += w.addr_high
            elif addr_sim < 0.50:
                score += w.addr_low

    date_cmp = compare_incorporated(rec_a.incorporated, rec_b.incorporated)
    if date_cmp == "exact":
        score += w.date_exact
    elif date_cmp == "year":
        score += w.date_year
    elif date_cmp == "mismatch":
        score += w.date_mismatch

    return score


def score_candidate_pair(
    row_a: Mapping[str, str],
    row_b: Mapping[str, str],
    weights: ScoringWeights | None = None,
) -> float:
    """Score two raw register row dictionaries."""
    return score_prepared_pair(prepare_record(row_a), prepare_record(row_b), weights=weights)


def reconcile_multifield(
    reg_a: Iterable[Mapping[str, str]],
    reg_b: Iterable[Mapping[str, str]],
    weights: ScoringWeights | None = None,
    blocking_config: BlockingConfig | None = None,
) -> set[tuple[str, str]]:
    """Block candidates and accept pairs scoring at or above the multi-field threshold."""
    w = weights or ScoringWeights()
    rows_b = list(reg_b)
    blocker = CandidateBlocker.build(rows_b, config=blocking_config)
    prepared_b = [
        prepare_record(row, norm_name=blocker.b_norm_names[idx])
        for idx, row in enumerate(rows_b)
    ]

    matches: set[tuple[str, str]] = set()
    for row_a in reg_a:
        rec_a = prepare_record(row_a)
        if not rec_a.norm_name:
            continue
        for idx in blocker.candidate_indices_for(row_a, norm_name=rec_a.norm_name):
            rec_b = prepared_b[idx]
            if not rec_b.norm_name:
                continue
            if score_prepared_pair(rec_a, rec_b, weights=w) >= w.threshold:
                matches.add((rec_a.record_id, rec_b.record_id))
    return matches


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for multi-field company reconciliation."""
    parser = argparse.ArgumentParser(description="Run multi-field entity reconciler.")
    parser.add_argument("register_a", type=Path, help="Path to register_a.csv")
    parser.add_argument("register_b", type=Path, help="Path to register_b.csv")
    parser.add_argument("matches_out", type=Path, help="Output matches.csv path")
    parser.add_argument("--threshold", type=float, default=0.85, help="Score threshold")
    args = parser.parse_args(argv)

    reg_a = load_register_rows(args.register_a)
    reg_b = load_register_rows(args.register_b)
    pairs = reconcile_multifield(reg_a, reg_b, weights=ScoringWeights(threshold=args.threshold))
    write_matches_csv(pairs, args.matches_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
