"""Generate a triage summary for Problem B claims.json."""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verifier" / "src"))

from claim_verifier.triage import (  # noqa: E402
    detect_cross_claim_conflicts,
    load_claims,
    triage_claims,
)


def render_markdown(
    claims_path: Path,
) -> tuple[str, Counter[str], list[tuple[str, str, str]]]:
    """Triage all claims and render a Markdown audit checklist."""
    claims = load_claims(claims_path)
    triaged = triage_claims(claims)
    conflicts = detect_cross_claim_conflicts(claims)
    tier_counts = Counter(item.triage.source_tier for item in triaged)

    lines = [
        "# Problem B claim triage",
        "",
        f"Audited {len(triaged)} claims from `claims.json` before primary-source lookup.",
        "",
        "## Source tier breakdown",
        "",
        f"* Primary official stated sources: {tier_counts['primary_official']}",
        f"* Secondary or NGO stated sources: {tier_counts['secondary_or_ngo']}",
        f"* Unverifiable or anonymous stated sources: {tier_counts['unverifiable_or_anonymous']}",
        "",
        "## Cross-claim tensions to verify",
        "",
    ]
    for cid1, cid2, note in conflicts:
        lines.append(f"* `{cid1}` and `{cid2}`: {note}")

    lines.extend(
        [
            "",
            "## Per-claim verification queue",
            "",
            "| Claim | `as_of` | Stated tier | Target authority | Risk flags |",
            "| :--- | :--- | :--- | :--- | :--- |",
        ]
    )
    for item in triaged:
        flags = ", ".join(item.triage.risk_flags) if item.triage.risk_flags else "none"
        lines.append(
            f"| `{item.claim.claim_id}` | {item.as_of_date.isoformat()} | "
            f"`{item.triage.source_tier}` | {item.triage.target_authority} | {flags} |"
        )
    lines.append("")
    return "\n".join(lines), tier_counts, conflicts


def main() -> int:
    parser = argparse.ArgumentParser(description="Triage Problem B claims.json.")
    parser.add_argument(
        "--claims",
        type=Path,
        default=Path("data/raw/problem_b/claims.json"),
        help="Path to Problem B claims.json",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("docs/claim-triage.md"),
        help="Output Markdown triage file",
    )
    args = parser.parse_args()

    markdown, tier_counts, conflicts = render_markdown(args.claims)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(markdown, encoding="utf-8")

    print("Tier counts:", dict(tier_counts))
    print("Cross-claim tensions:", len(conflicts))
    for conflict in conflicts:
        print(" ", conflict)
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
