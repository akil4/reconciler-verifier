"""Stopword-filtered rare-token and multi-key candidate blocking."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import combinations

from entity_reconciler.normalize import normalize_company_name

_REPEAT_CHAR_RE = re.compile(r"(.)\1+")
_ALNUM_TOKEN_RE = re.compile(r"[a-z0-9]+")


def squash_repeats(token: str) -> str:
    """Collapse consecutive duplicate letters inside a token."""
    return _REPEAT_CHAR_RE.sub(r"\1", token)


def normalize_address_key(address: str) -> str:
    """Return lowercase alphanumeric tokens for multi-word address matching."""
    tokens = _ALNUM_TOKEN_RE.findall(address.lower())
    return " ".join(tokens) if len(tokens) >= 2 else ""


@dataclass(frozen=True)
class BlockingConfig:
    """Configuration thresholds for DF-banded multi-key candidate blocking."""

    stopword_ratio: float = 0.03
    min_stopword_df: int = 25
    single_token_ratio: float = 0.008
    min_single_df: int = 15
    max_bucket_size: int = 220
    prefix_len: int = 4
    max_pair_tokens: int = 4


class CandidateBlocker:
    """Integer-indexed inverted index over rare tokens, token pairs, names, and addresses."""

    def __init__(
        self,
        index: dict[tuple[str, ...], list[int]],
        doc_freq: Counter[str],
        stopwords: frozenset[str],
        max_single_df: int,
        config: BlockingConfig,
        b_ids: list[str],
        b_norm_names: list[str],
        b_rows: list[Mapping[str, str]],
    ) -> None:
        self._index = index
        self.doc_freq = doc_freq
        self.stopwords = stopwords
        self._max_single_df = max_single_df
        self.config = config
        self.b_ids = b_ids
        self.b_norm_names = b_norm_names
        self.b_rows = b_rows

    @classmethod
    def build(
        cls,
        reg_b: Iterable[Mapping[str, str]],
        config: BlockingConfig | None = None,
    ) -> CandidateBlocker:
        """Build a multi-key inverted index over register B records."""
        cfg = config or BlockingConfig()
        rows_b = list(reg_b)
        doc_freq: Counter[str] = Counter()
        b_ids: list[str] = []
        b_norm_names: list[str] = []
        parsed: list[tuple[int, str, list[str], str, str]] = []

        for idx, row in enumerate(rows_b):
            bid = row["record_id"].strip()
            norm_name = normalize_company_name(row.get("name", ""))
            b_ids.append(bid)
            b_norm_names.append(norm_name)
            tokens = norm_name.split() if norm_name else []
            if tokens:
                doc_freq.update(set(tokens))
            jur = row.get("jurisdiction", "").strip().lower()
            addr_key = normalize_address_key(row.get("address_line", ""))
            parsed.append((idx, norm_name, tokens, jur, addr_key))

        n_rows = len(rows_b)
        max_pair_df = max(cfg.min_stopword_df, int(cfg.stopword_ratio * n_rows))
        max_single_df = max(cfg.min_single_df, int(cfg.single_token_ratio * n_rows))
        stopwords = frozenset(tok for tok, cnt in doc_freq.items() if cnt > max_pair_df)

        index: dict[tuple[str, ...], list[int]] = defaultdict(list)
        for idx, norm_name, tokens, jur, addr_key in parsed:
            if tokens:
                uniq = list(dict.fromkeys(tokens))
                kept = [tok for tok in uniq if tok not in stopwords] or uniq
                for t1, t2 in combinations(kept[: cfg.max_pair_tokens], 2):
                    p1 = squash_repeats(t1)[: cfg.prefix_len]
                    p2 = squash_repeats(t2)[: cfg.prefix_len]
                    low, high = (p1, p2) if p1 <= p2 else (p2, p1)
                    index[("p2", low, high)].append(idx)
                for tok in kept:
                    if doc_freq.get(tok, 0) <= max_single_df:
                        squashed = squash_repeats(tok)
                        index[("tj", squashed, jur)].append(idx)
                        index[("tall", squashed)].append(idx)
                index[("exact", norm_name)].append(idx)
            if addr_key:
                index[("addr", addr_key)].append(idx)

        return cls(
            index=dict(index),
            doc_freq=doc_freq,
            stopwords=stopwords,
            max_single_df=max_single_df,
            config=cfg,
            b_ids=b_ids,
            b_norm_names=b_norm_names,
            b_rows=rows_b,
        )

    def query_keys_for(
        self,
        row: Mapping[str, str],
        norm_name: str | None = None,
    ) -> list[tuple[str, ...]]:
        """Generate lookup keys for one register A record."""
        cfg = self.config
        resolved = (
            norm_name if norm_name is not None else normalize_company_name(row.get("name", ""))
        )
        tokens = resolved.split() if resolved else []
        jur = row.get("jurisdiction", "").strip().lower()
        addr_key = normalize_address_key(row.get("address_line", ""))

        keys: list[tuple[str, ...]] = []
        if tokens:
            uniq = list(dict.fromkeys(tokens))
            kept = [tok for tok in uniq if tok not in self.stopwords] or uniq
            for t1, t2 in combinations(kept[: cfg.max_pair_tokens], 2):
                p1 = squash_repeats(t1)[: cfg.prefix_len]
                p2 = squash_repeats(t2)[: cfg.prefix_len]
                low, high = (p1, p2) if p1 <= p2 else (p2, p1)
                keys.append(("p2", low, high))
            for tok in kept:
                if self.doc_freq.get(tok, 0) <= self._max_single_df:
                    squashed = squash_repeats(tok)
                    if jur:
                        keys.append(("tj", squashed, jur))
                        keys.append(("tj", squashed, ""))
                    else:
                        keys.append(("tall", squashed))
            keys.append(("exact", resolved))
        if addr_key:
            keys.append(("addr", addr_key))
        return keys

    def candidate_indices_for(
        self,
        row: Mapping[str, str],
        norm_name: str | None = None,
    ) -> set[int]:
        """Return candidate register B row indices for one register A row."""
        max_bucket = self.config.max_bucket_size
        cands: set[int] = set()
        for key in self.query_keys_for(row, norm_name=norm_name):
            bucket = self._index.get(key)
            if not bucket:
                continue
            if key[0] == "exact" or len(bucket) <= max_bucket:
                cands.update(bucket)
        return cands

    def candidates_for(self, row: Mapping[str, str], norm_name: str | None = None) -> set[str]:
        """Return candidate register B record IDs for one register A row."""
        b_ids = self.b_ids
        return {b_ids[idx] for idx in self.candidate_indices_for(row, norm_name=norm_name)}
