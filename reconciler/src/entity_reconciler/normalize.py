"""Boundary-safe normalization for company names and metadata strings."""

from __future__ import annotations

import re
import unicodedata

PLACEHOLDER_VALUES = frozenset({"", "-", "n/a", "na", "null", "none"})

TOKEN_ABBREVIATIONS: dict[str, str] = {
    "intl": "international",
    "engg": "engineering",
    "bros": "brothers",
    "tech": "technologies",
    "pharma": "pharmaceuticals",
    "infra": "infrastructure",
    "inds": "industries",
    "ent": "enterprises",
    "elec": "electronics",
    "chem": "chemicals",
}

LEGAL_TAIL_TOKENS = frozenset(
    {
        "ltd",
        "limited",
        "inc",
        "incorporated",
        "corp",
        "corporation",
        "llc",
        "plc",
        "pte",
        "pvt",
        "p",
        "gmbh",
        "sarl",
        "ltda",
        "fze",
        "co",
        "sa",
        "ag",
        "bv",
        "nv",
        "kk",
        "kabushiki",
        "kaisha",
        "aktiengesellschaft",
        "private",
    }
)


def _fold_ascii(text: str) -> str:
    """Fold Unicode characters into plain ASCII equivalents."""
    decomposed = unicodedata.normalize("NFKD", text)
    return decomposed.encode("ascii", "ignore").decode("ascii")


def normalize_company_name(name: str) -> str:
    """Normalize casing, punctuation, abbreviations, and trailing legal forms safely."""
    stripped = name.strip()
    if stripped.lower() in PLACEHOLDER_VALUES:
        return ""

    text = _fold_ascii(stripped).lower()
    text = text.replace("&", " and ")
    text = re.sub(r"\bo\s*/\s*s\b", " overseas ", text)
    text = re.sub(r"(?<=[a-z]{2})\.(?=[a-z])", " ", text)
    text = text.replace(".", "")
    text = re.sub(r"[^a-z0-9\s]", " ", text)

    base_tokens = [TOKEN_ABBREVIATIONS.get(tok, tok) for tok in text.split()]
    if not base_tokens:
        return ""

    trimmed = list(base_tokens)
    stripped_legal = False
    while trimmed and trimmed[-1] in LEGAL_TAIL_TOKENS:
        trimmed.pop()
        stripped_legal = True

    if stripped_legal and trimmed and trimmed[-1] == "and":
        trimmed.pop()

    if not trimmed:
        return " ".join(base_tokens)

    return " ".join(trimmed)
