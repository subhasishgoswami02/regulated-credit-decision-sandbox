"""Command line for the decision sandbox. Runs fully offline, no API keys.

  python cli.py batch              decide every synthetic sample, print a table
  python cli.py decide '<json>'    decide one applicant passed as a JSON string
  python cli.py policy-version     print the current policy content hash

Every decision is appended to audit_log.jsonl.
"""
from __future__ import annotations

import json
import pathlib
import sys

from audit import append, utcnow_iso
from engine import DECLINE, REVIEW, decide, load_policy, policy_version

ROOT = pathlib.Path(__file__).resolve().parent
AUDIT_PATH = ROOT / "audit_log.jsonl"


def _detail(d) -> str:
    if d.outcome == DECLINE:
        return ", ".join(d.reason_codes)
    if d.outcome == REVIEW:
        return ", ".join(d.review_flags)
    return f"tier {d.pricing['tier']} at {d.pricing['apr']}%, {d.pricing['approved_amount']}"


def cmd_batch() -> int:
    policy = load_policy()
    apps = json.loads((ROOT / "data" / "sample_applications.json").read_text())
    print(f"policy version: {policy['_version']}")
    print(f"{'ref':<10}{'outcome':<10}detail")
    print("-" * 60)
    for app in apps:
        d = decide(app, policy)
        append(d.to_record(utcnow_iso()), AUDIT_PATH)
        print(f"{d.applicant_ref:<10}{d.outcome:<10}{_detail(d)}")
    return 0


def cmd_decide(raw: str) -> int:
    policy = load_policy()
    d = decide(json.loads(raw), policy)
    record = d.to_record(utcnow_iso())
    append(record, AUDIT_PATH)
    print(json.dumps(record, indent=2))
    return 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] == "batch":
        return cmd_batch()
    if argv[0] == "decide" and len(argv) > 1:
        return cmd_decide(argv[1])
    if argv[0] == "policy-version":
        print(policy_version())
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
