"""Format and schema validation for Problem B answers.json and claims_check.json."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from claim_verifier.brier import VERDICTS, summarize_expected_score

VALID_VERDICTS = frozenset(VERDICTS)
REQUIRED_ANSWER_FIELDS = frozenset(
    {"claim_id", "verdict", "confidence", "primary_source", "reasoning"}
)
REQUIRED_CLAIMS_CHECK_FIELDS = (
    "expected_correct",
    "expected_brier",
    "how_you_measured",
)


@dataclass(frozen=True)
class AnswersFormatResult:
    """Validation outcome for Problem B answers.json."""

    ok: bool
    answer_count: int
    errors: tuple[str, ...]


def validate_answers_format(
    answers_path: Path,
    claims_path: Path | None = None,
) -> AnswersFormatResult:
    """Mirror Problem B check_format.py validation rules on answers.json."""
    errors: list[str] = []

    try:
        answers = json.loads(answers_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return AnswersFormatResult(
            ok=False,
            answer_count=0,
            errors=(f"no such file: {answers_path}",),
        )
    except json.JSONDecodeError as exc:
        return AnswersFormatResult(
            ok=False,
            answer_count=0,
            errors=(f"{answers_path} is not valid JSON ({exc})",),
        )

    claims: list[dict[str, object]] | None = None
    if claims_path is not None:
        try:
            claims = json.loads(claims_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return AnswersFormatResult(
                ok=False,
                answer_count=0,
                errors=(f"no such file: {claims_path}",),
            )

    if not isinstance(answers, list):
        return AnswersFormatResult(
            ok=False,
            answer_count=0,
            errors=("answers.json must be a JSON array of objects",),
        )

    got = [a.get("claim_id") for a in answers if isinstance(a, dict)]
    if claims is not None:
        want = [c["claim_id"] for c in claims]
        for cid in want:
            if cid not in got:
                errors.append(f"missing an answer for {cid}")
        for cid in got:
            if cid not in want:
                errors.append(f"{cid} is not a claim in claims.json")
    dupes = {cid for cid in got if cid is not None and got.count(cid) > 1}
    for cid in sorted(dupes):
        errors.append(f"{cid} answered more than once")

    for idx, entry in enumerate(answers):
        where = entry.get("claim_id", f"entry {idx}") if isinstance(entry, dict) else f"entry {idx}"
        if not isinstance(entry, dict):
            errors.append(f"{where}: not a JSON object")
            continue
        for key in sorted(REQUIRED_ANSWER_FIELDS - set(entry)):
            errors.append(f"{where}: missing field {key!r}")
        verdict = entry.get("verdict")
        if verdict is not None and verdict not in VALID_VERDICTS:
            errors.append(f"{where}: verdict {verdict!r} must be one of {sorted(VALID_VERDICTS)}")
        conf = entry.get("confidence")
        if conf is not None:
            if not isinstance(conf, (int, float)) or isinstance(conf, bool):
                errors.append(f"{where}: confidence must be a number, got {conf!r}")
            elif not (0.34 <= conf <= 1.0):
                errors.append(f"{where}: confidence {conf} is outside 0.34 to 1.0")
        reasoning = entry.get("reasoning")
        if isinstance(reasoning, str) and not reasoning.strip():
            errors.append(f"{where}: reasoning is empty")
        src = entry.get("primary_source")
        if verdict in {"supported", "contradicted"} and isinstance(src, str) and not src.strip():
            errors.append(f"{where}: verdict is {verdict} but primary_source is empty")

    return AnswersFormatResult(ok=not errors, answer_count=len(answers), errors=tuple(errors))


def validate_claims_check_payload(
    payload: Mapping[str, object],
    total_claims: int = 30,
) -> tuple[str, ...]:
    """Validate Problem B claims_check.json fields and bounds."""
    errors: list[str] = []
    for key in REQUIRED_CLAIMS_CHECK_FIELDS:
        if key not in payload:
            errors.append(f"missing required field {key!r}")

    if "expected_correct" in payload:
        ec = payload["expected_correct"]
        if not isinstance(ec, (int, float)) or isinstance(ec, bool):
            errors.append(f"expected_correct must be a number, got {ec!r}")
        elif not (0 <= float(ec) <= total_claims):
            errors.append(f"expected_correct={ec} outside 0..{total_claims}")

    if "expected_brier" in payload:
        eb = payload["expected_brier"]
        if not isinstance(eb, (int, float)) or isinstance(eb, bool):
            errors.append(f"expected_brier must be a number, got {eb!r}")
        elif not (0.0 <= float(eb) <= 2.0):
            errors.append(f"expected_brier={eb} outside 0.0..2.0")

    if "how_you_measured" in payload:
        desc = payload["how_you_measured"]
        if not isinstance(desc, str) or not desc.strip():
            errors.append("how_you_measured must be a non-empty string")

    return tuple(errors)


def run_official_b_checker(checker_path: Path, answers_path: Path, claims_path: Path) -> int:
    """Run the starter Problem B check_format.py script and return its exit code."""
    proc = subprocess.run(
        [sys.executable, str(checker_path), str(answers_path), str(claims_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.stdout:
        print(proc.stdout.strip())
    if proc.stderr:
        print(proc.stderr.strip(), file=sys.stderr)
    return proc.returncode


def main(argv: list[str] | None = None) -> int:
    """Validate answers.json and print calibrated expected Brier statistics."""
    parser = argparse.ArgumentParser(description="Validate and score Problem B answers.json.")
    parser.add_argument("--answers", type=Path, required=True, help="Path to answers.json")
    parser.add_argument(
        "--claims",
        type=Path,
        default=Path("data/raw/problem_b/claims.json"),
        help="Path to Problem B claims.json",
    )
    parser.add_argument(
        "--official-checker",
        type=Path,
        default=None,
        help="Optional path to Problem B check_format.py",
    )
    parser.add_argument(
        "--claims-check",
        type=Path,
        default=None,
        help="Optional path to Problem B claims_check.json",
    )
    args = parser.parse_args(argv)

    claims_file = args.claims if args.claims.exists() else None
    fmt = validate_answers_format(args.answers, claims_file)
    if not fmt.ok:
        for err in fmt.errors:
            print(f"FORMAT ERROR: {err}", file=sys.stderr)
        return 1

    if args.official_checker is not None:
        if claims_file is None:
            print(f"FORMAT ERROR: missing claims file: {args.claims}", file=sys.stderr)
            return 1
        rc = run_official_b_checker(args.official_checker, args.answers, claims_file)
        if rc != 0:
            return rc

    entries = json.loads(args.answers.read_text(encoding="utf-8"))
    summary = summarize_expected_score(entries)
    if args.claims_check is not None:
        check_payload = json.loads(args.claims_check.read_text(encoding="utf-8"))
        check_errors = validate_claims_check_payload(check_payload, total_claims=summary.count)
        if check_errors:
            for err in check_errors:
                print(f"CLAIMS CHECK ERROR: {err}", file=sys.stderr)
            return 1

    print(f"Format OK: {summary.count} answers")
    print(
        f"Expected correct={summary.expected_correct:.2f}/{summary.count}  "
        f"Expected Brier={summary.expected_brier:.4f}  "
        f"High confidence (>=0.9)={summary.high_confidence_count}"
    )
    print(f"Verdicts: {summary.verdict_counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
