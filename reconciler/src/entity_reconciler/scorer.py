"""Weighted multi-column similarity scorer with sibling-conflict filtering."""

from __future__ import annotations

import argparse
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from entity_reconciler._fuzz import fuzz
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
from entity_reconciler.normalize import fold_ascii, normalize_company_name

_ALNUM_RUN_RE = re.compile(r"[a-z0-9]+")
_ADDR_NUM_RE = re.compile(r"\b\d+\b")
_CONNECTOR_TOKENS = frozenset({"and", "co", "the"})


@dataclass(frozen=True)
class PreparedRecord:
    """Pre-normalized fields for fast candidate pair scoring."""

    record_id: str
    norm_name: str
    content_tokens: tuple[str, ...]
    no_space: str
    raw_no_space: str
    jurisdiction: str
    city: str
    address: str
    address_nums: frozenset[str]
    incorporated: ParsedDate | None


@dataclass(frozen=True)
class ScoringWeights:
    """Weights, conflict penalties, and threshold for multi-column company matching."""

    threshold: float = 0.94
    jur_match: float = 0.04
    jur_mismatch: float = -0.40
    city_match: float = 0.03
    city_mismatch: float = -0.14
    addr_exact: float = 0.16
    addr_high: float = 0.08
    addr_low: float = -0.08
    addr_num_mismatch: float = -0.12
    date_exact: float = 0.15
    date_year: float = 0.07
    date_mismatch: float = -0.30
    min_token_cutoff: float = 0.72
    sibling_penalty_scale: float = 0.25


def prepare_record(row: Mapping[str, str], norm_name: str | None = None) -> PreparedRecord:
    """Normalize all fields of one register row."""
    raw_name = row.get("name", "")
    resolved_name = norm_name if norm_name is not None else normalize_company_name(raw_name)
    tokens = resolved_name.split() if resolved_name else []
    content = tuple(tok for tok in tokens if tok not in _CONNECTOR_TOKENS) or tuple(tokens)
    raw_folded = fold_ascii(raw_name).lower()
    raw_no_space = "".join(_ALNUM_RUN_RE.findall(raw_folded))
    address = normalize_address(row.get("address_line", ""))

    return PreparedRecord(
        record_id=row["record_id"].strip(),
        norm_name=resolved_name,
        content_tokens=content,
        no_space=resolved_name.replace(" ", ""),
        raw_no_space=raw_no_space,
        jurisdiction=row.get("jurisdiction", "").strip().lower(),
        city=normalize_city(row.get("city", "")),
        address=address,
        address_nums=frozenset(_ADDR_NUM_RE.findall(address)),
        incorporated=parse_incorporated(row.get("incorporated", "")),
    )


def _min_token_alignment(tokens_a: tuple[str, ...], tokens_b: tuple[str, ...]) -> float:
    """Return the lowest best-match ratio across both records' distinctive tokens."""
    if not tokens_a or not tokens_b:
        return 0.0
    fuzz_ratio = fuzz.ratio
    min_a = min(max(fuzz_ratio(ta, tb) for tb in tokens_b) for ta in tokens_a)
    min_b = min(max(fuzz_ratio(tb, ta) for ta in tokens_a) for tb in tokens_b)
    return min(min_a, min_b) / 100.0


def score_prepared_pair(
    rec_a: PreparedRecord,
    rec_b: PreparedRecord,
    weights: ScoringWeights | None = None,
    early_exit_below: float | None = None,
) -> float:
    """Compute weighted similarity across name, metadata, and sibling token alignment."""
    if not rec_a.norm_name or not rec_b.norm_name:
        return 0.0

    w = weights or ScoringWeights()
    if rec_a.norm_name == rec_b.norm_name:
        name_sim = 1.0
        ns_ratio = 1.0
        raw_ns_ratio = 1.0
        is_trunc = False
    else:
        ratio = fuzz.ratio(rec_a.norm_name, rec_b.norm_name) / 100.0
        tsort = fuzz.token_sort_ratio(rec_a.norm_name, rec_b.norm_name) / 100.0
        ns_ratio = fuzz.ratio(rec_a.no_space, rec_b.no_space) / 100.0
        raw_ns_ratio = fuzz.ratio(rec_a.raw_no_space, rec_b.raw_no_space) / 100.0
        short, long_s = (
            (rec_a.norm_name, rec_b.norm_name)
            if len(rec_a.norm_name) <= len(rec_b.norm_name)
            else (rec_b.norm_name, rec_a.norm_name)
        )
        is_trunc = len(short) >= 8 and long_s.startswith(short)
        name_sim = max(0.70 * ratio + 0.30 * tsort, ns_ratio * 0.96, raw_ns_ratio * 0.94)
        if is_trunc:
            name_sim = max(name_sim, 0.88)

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
        elif rec_a.address_nums and rec_b.address_nums and not (
            rec_a.address_nums & rec_b.address_nums
        ):
            score += w.addr_num_mismatch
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

    if early_exit_below is not None and score < early_exit_below:
        return score

    if rec_a.norm_name != rec_b.norm_name and not (
        ns_ratio >= 0.90 or raw_ns_ratio >= 0.90 or is_trunc
    ):
        min_tok = _min_token_alignment(rec_a.content_tokens, rec_b.content_tokens)
        if min_tok < w.min_token_cutoff:
            score -= w.sibling_penalty_scale * (1.0 - min_tok)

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
    threshold = w.threshold
    for row_a in reg_a:
        rec_a = prepare_record(row_a)
        if not rec_a.norm_name:
            continue
        for idx in blocker.candidate_indices_for(row_a, norm_name=rec_a.norm_name):
            rec_b = prepared_b[idx]
            if not rec_b.norm_name:
                continue
            if (
                score_prepared_pair(rec_a, rec_b, weights=w, early_exit_below=threshold)
                >= threshold
            ):
                matches.add((rec_a.record_id, rec_b.record_id))
    return matches


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for multi-field company reconciliation."""
    parser = argparse.ArgumentParser(description="Run multi-field entity reconciler.")
    parser.add_argument("register_a", type=Path, help="Path to register_a.csv")
    parser.add_argument("register_b", type=Path, help="Path to register_b.csv")
    parser.add_argument("matches_out", type=Path, help="Output matches.csv path")
    parser.add_argument("--threshold", type=float, default=0.94, help="Score threshold")
    args = parser.parse_args(argv)

    reg_a = load_register_rows(args.register_a)
    reg_b = load_register_rows(args.register_b)
    pairs = reconcile_multifield(reg_a, reg_b, weights=ScoringWeights(threshold=args.threshold))
    write_matches_csv(pairs, args.matches_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
