"""Claim loading, as_of date checking, and secondary-source trap triage."""

from __future__ import annotations

import datetime as dt
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

_DATE_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_NUMBER_OR_DATE_RE = re.compile(
    r"\b(?:\d{1,4}|twelve|thirty|sixtieth|first|30th|32nd|100th|166th)\b",
    re.IGNORECASE,
)

_SECONDARY_PATTERNS = ("press coverage", "press release", "reported in", "news")
_PRIVATE_PATTERNS = (
    "anonymity",
    "confidential",
    "closed-door",
    "closed session",
    "privately",
    "internal legal assessment",
    "conference participants",
    "diplomatic sources",
    "procedural accounts",
    "has not been made public",
    "withdrawn before formal tabling",
)
_TEMPORAL_PATTERNS = (
    "currently",
    "as of",
    "entered into force",
    "withdrawn",
    "withdrawal",
    "most recent",
    "never ratified",
)

_AUTHORITY_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (
        ("treaty collection", "rome statute", "arms trade treaty", "paris agreement"),
        "UN Treaty Collection",
    ),
    (("bbnj",), "UN Treaty Collection / BBNJ Text"),
    (("tpnw", "prohibition of nuclear weapons"), "UN Treaty Collection"),
    (("wto", "world trade organization"), "WTO Members and Observers"),
    (("nato", "north atlantic treaty"), "NATO Member Countries"),
    (("iaea",), "IAEA Board of Governors Public Records"),
    (("un budget", "liquidity measures", "depositary section"), "UN Secretariat Budget Docs"),
)


@dataclass(frozen=True)
class ClaimRecord:
    """Single claim entry from Problem B claims.json."""

    claim_id: str
    claim: str
    stated_source: str
    as_of: str


@dataclass(frozen=True)
class SourceTriage:
    """Risk classification and authoritative verification target for a claim."""

    source_tier: str
    target_authority: str
    risk_flags: tuple[str, ...]


@dataclass(frozen=True)
class TriagedClaim:
    """Claim paired with parsed as_of date and source triage."""

    claim: ClaimRecord
    as_of_date: dt.date
    triage: SourceTriage


def validate_as_of_date(raw_date: str) -> dt.date:
    """Parse strict YYYY-MM-DD as_of date string."""
    stripped = raw_date.strip()
    if not _DATE_ISO_RE.match(stripped):
        raise ValueError(f"Expected YYYY-MM-DD as_of date, got {raw_date!r}")
    return dt.date.fromisoformat(stripped)


def load_claims(path: Path) -> list[ClaimRecord]:
    """Load Problem B claims.json into typed ClaimRecord entries."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [
        ClaimRecord(
            claim_id=str(item["claim_id"]),
            claim=str(item["claim"]),
            stated_source=str(item["stated_source"]),
            as_of=str(item["as_of"]),
        )
        for item in raw
    ]


def _infer_authority(combined_lower: str) -> str:
    for keywords, authority in _AUTHORITY_RULES:
        if any(kw in combined_lower for kw in keywords):
            return authority
    return "Official Primary Record"


def classify_stated_source(stated_source: str, claim_text: str) -> SourceTriage:
    """Classify source reliability and flag secondary or non-public traps."""
    src_lower = stated_source.lower()
    claim_lower = claim_text.lower()
    combined = f"{src_lower} {claim_lower}"

    is_secondary = any(pat in src_lower for pat in _SECONDARY_PATTERNS)
    is_private = any(pat in combined for pat in _PRIVATE_PATTERNS)

    if is_secondary:
        source_tier = "secondary_or_ngo"
    elif is_private:
        source_tier = "unverifiable_or_anonymous"
    else:
        source_tier = "primary_official"

    flags: list[str] = []
    if is_secondary:
        flags.append("secondary_source_trap")
    if is_private:
        flags.append("anonymous_or_private_claim")
    if any(pat in claim_lower for pat in _TEMPORAL_PATTERNS):
        flags.append("temporal_snapshot")
    if _NUMBER_OR_DATE_RE.search(claim_text):
        flags.append("numeric_or_date_precision")

    return SourceTriage(
        source_tier=source_tier,
        target_authority=_infer_authority(combined),
        risk_flags=tuple(flags),
    )


def triage_claims(claims: Iterable[ClaimRecord]) -> list[TriagedClaim]:
    """Validate as_of dates and triage each claim in input order."""
    return [
        TriagedClaim(
            claim=c,
            as_of_date=validate_as_of_date(c.as_of),
            triage=classify_stated_source(c.stated_source, c.claim),
        )
        for c in claims
    ]


def detect_cross_claim_conflicts(claims: Iterable[ClaimRecord]) -> list[tuple[str, str, str]]:
    """Flag pairs of claims that assert potentially conflicting numbers or years."""
    items = list(claims)
    conflicts: list[tuple[str, str, str]] = []

    for c1, c2 in combinations(items, 2):
        t1 = c1.claim.lower()
        t2 = c2.claim.lower()
        if "world trade organization" in t1 and "world trade organization" in t2:
            if ("164 members" in t1 and "166th" in t2) or (
                "166th" in t1 and "164 members" in t2
            ):
                conflicts.append(
                    (c1.claim_id, c2.claim_id, "WTO member count tension, 164 versus 166")
                )
        if "sweden" in t1 and "sweden" in t2 and "nato" in t1 + t2:
            if ("2024" in t1 and "2023" in t2) or ("2023" in t1 and "2024" in t2):
                conflicts.append(
                    (c1.claim_id, c2.claim_id, "Sweden NATO accession year, 2023 versus 2024")
                )
        if "bbnj" in t1 and "bbnj" in t2 and "entered into force" in t1 + t2 and (
            "60 days" in t1 or "60 days" in t2
        ):
            conflicts.append(
                (c1.claim_id, c2.claim_id, "BBNJ entry-into-force lag versus date check")
            )
        if "tonga" in t1 and "tonga" in t2:
            conflicts.append((c1.claim_id, c2.claim_id, "Tonga TPNW status cross-check"))

    return conflicts
