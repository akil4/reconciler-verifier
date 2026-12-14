"""Structured parsers and comparison helpers for metadata fields."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

from entity_reconciler.normalize import PLACEHOLDER_VALUES, fold_ascii

_ISO_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_SLASH_DATE_RE = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
_MONTH_NAME_RE = re.compile(r"^(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})$")
_MON_FIRST_RE = re.compile(r"^([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})$")
_YEAR_ONLY_RE = re.compile(r"^(\d{4})$")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]")

_MONTH_MAP: dict[str, int] = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}


@dataclass(frozen=True)
class ParsedDate:
    """Parsed incorporation date retaining ambiguous day/month interpretations."""

    year: int
    candidate_dates: frozenset[tuple[int, int, int]]


def _valid_year(year: int) -> bool:
    return 1800 <= year <= 2100


def _valid_ymd(year: int, month: int, day: int) -> tuple[int, int, int] | None:
    if not _valid_year(year):
        return None
    try:
        dt.date(year, month, day)
    except ValueError:
        return None
    return (year, month, day)


def parse_incorporated(raw: str) -> ParsedDate | None:
    """Parse ISO, slash DD/MM or MM/DD, named-month, and year-only incorporation dates."""
    stripped = raw.strip()
    if stripped.lower() in PLACEHOLDER_VALUES:
        return None

    if match := _ISO_DATE_RE.match(stripped):
        year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
        ymd = _valid_ymd(year, month, day)
        return ParsedDate(year=year, candidate_dates=frozenset((ymd,))) if ymd else None

    if match := _SLASH_DATE_RE.match(stripped):
        first, second, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
        candidates = {
            ymd
            for ymd in (_valid_ymd(year, second, first), _valid_ymd(year, first, second))
            if ymd is not None
        }
        return ParsedDate(year=year, candidate_dates=frozenset(candidates)) if candidates else None

    if match := _MONTH_NAME_RE.match(stripped):
        day = int(match.group(1))
        month = _MONTH_MAP.get(match.group(2).lower())
        year = int(match.group(3))
        ymd = _valid_ymd(year, month, day) if month else None
        return ParsedDate(year=year, candidate_dates=frozenset((ymd,))) if ymd else None

    if match := _MON_FIRST_RE.match(stripped):
        month = _MONTH_MAP.get(match.group(1).lower())
        day = int(match.group(2))
        year = int(match.group(3))
        ymd = _valid_ymd(year, month, day) if month else None
        return ParsedDate(year=year, candidate_dates=frozenset((ymd,))) if ymd else None

    if match := _YEAR_ONLY_RE.match(stripped):
        year = int(match.group(1))
        return ParsedDate(year=year, candidate_dates=frozenset()) if _valid_year(year) else None

    return None


def compare_incorporated(date_a: ParsedDate | None, date_b: ParsedDate | None) -> str:
    """Compare two parsed dates, returning missing, exact, year, or mismatch."""
    if date_a is None or date_b is None:
        return "missing"
    if date_a.year != date_b.year:
        return "mismatch"
    if date_a.candidate_dates and date_b.candidate_dates:
        if date_a.candidate_dates & date_b.candidate_dates:
            return "exact"
        return "mismatch"
    return "year"


def normalize_city(raw: str) -> str:
    """Normalize city text, stripping address prefixes before a comma."""
    stripped = raw.strip()
    if stripped.lower() in PLACEHOLDER_VALUES:
        return ""
    if "," in stripped:
        stripped = stripped.rsplit(",", 1)[-1].strip()
    text = fold_ascii(stripped).lower()
    text = _NON_ALNUM_RE.sub(" ", text)
    return " ".join(text.split())


def cities_match(city_a: str, city_b: str) -> bool | None:
    """Compare normalized cities, supporting three-letter city abbreviations."""
    if not city_a or not city_b:
        return None
    if city_a == city_b:
        return True
    short, full = (city_a, city_b) if len(city_a) <= len(city_b) else (city_b, city_a)
    if len(short) == 3 and " " not in short and full.startswith(short):
        return True
    return False


def normalize_address(raw: str) -> str:
    """Fold Unicode and strip punctuation from an address line."""
    stripped = raw.strip()
    if stripped.lower() in PLACEHOLDER_VALUES:
        return ""
    text = fold_ascii(stripped).lower()
    text = _NON_ALNUM_RE.sub(" ", text)
    return " ".join(text.split())
