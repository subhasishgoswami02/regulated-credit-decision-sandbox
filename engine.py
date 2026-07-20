"""Deterministic decision engine for a synthetic regulated-lending policy.

Nothing here is real. Policies, thresholds, applicants, and reason-code text are
illustrative and do not represent any lender's actual underwriting. The point of
the project is the shape of the system, not the numbers.

Design stance:
  policy is data, code is the interpreter. Thresholds live in versioned YAML, so
  a policy change is a reviewable diff, not a code change. Every decision records
  the policy version that produced it, so it can be reproduced later.
"""
from __future__ import annotations

import dataclasses
import hashlib
import pathlib
from typing import Any

import yaml

ROOT = pathlib.Path(__file__).resolve().parent
POLICY_DIR = ROOT / "policy"

APPROVE = "APPROVE"
DECLINE = "DECLINE"
REVIEW = "REVIEW"

# Regulation B convention: disclose the principal reasons, not every rule missed.
MAX_PRINCIPAL_REASONS = 4


def policy_version(policy_dir: pathlib.Path = POLICY_DIR) -> str:
    """Content hash of the policy files. Changes whenever any threshold changes."""
    h = hashlib.sha256()
    for path in sorted(policy_dir.glob("*.yaml")):
        h.update(path.read_bytes())
    return h.hexdigest()[:12]


def load_policy(policy_dir: pathlib.Path = POLICY_DIR) -> dict[str, Any]:
    policy: dict[str, Any] = {}
    for name in ("eligibility", "pricing", "adverse_action_codes"):
        with open(policy_dir / f"{name}.yaml") as f:
            policy[name] = yaml.safe_load(f)
    policy["_version"] = policy_version(policy_dir)
    return policy


@dataclasses.dataclass
class Decision:
    outcome: str
    reason_codes: list[str]
    reasons: list[str]
    pricing: dict[str, Any] | None
    review_flags: list[str]
    policy_version: str
    applicant_ref: str

    def to_record(self, timestamp: str) -> dict[str, Any]:
        return {
            "timestamp": timestamp,
            "applicant_ref": self.applicant_ref,
            "outcome": self.outcome,
            "reason_codes": self.reason_codes,
            "reasons": self.reasons,
            "pricing": self.pricing,
            "review_flags": self.review_flags,
            "policy_version": self.policy_version,
        }


def _dedup(seq: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def _price(application: dict[str, Any], policy: dict[str, Any]) -> dict[str, Any]:
    pricing = policy["pricing"]
    score = application.get("credit_score")
    amount = application.get("requested_amount") or 0
    if score is None:
        tier = {"name": "thin-file", **pricing["thin_file"]}
    else:
        tier = pricing["tiers"][-1]
        for candidate in pricing["tiers"]:  # ordered high to low min_score
            if score >= candidate["min_score"]:
                tier = candidate
                break
    approved = min(amount, tier["max_amount"])
    return {
        "tier": tier["name"],
        "apr": tier["apr"],
        "requested_amount": amount,
        "approved_amount": approved,
    }


def decide(application: dict[str, Any], policy: dict[str, Any]) -> Decision:
    """Evaluate one application. Declines carry adverse-action codes; borderline
    cases route to human review instead of being auto-declined."""
    elig = policy["eligibility"]
    code_text = policy["adverse_action_codes"]
    ref = application.get("applicant_ref", "unknown")

    reason_codes: list[str] = []
    review_flags: list[str] = []

    # 1. Completeness
    missing = [f for f in elig["required_fields"] if application.get(f) in (None, "")]
    if missing:
        reason_codes.append("AA06")

    # 2. Age
    if application.get("age", 0) < elig["minimum_age"]:
        reason_codes.append("AA07")

    # 3. Country served
    if application.get("country") not in elig["served_countries"]:
        reason_codes.append("AA05")

    # 4. Visa / residency
    if application.get("visa_status") not in elig["eligible_visa_statuses"]:
        reason_codes.append("AA04")

    # 5. Program enrollment
    if application.get("program") not in elig["eligible_programs"]:
        reason_codes.append("AA08")

    # 6. Requested amount above cap: not a decline on its own, route to review
    if (application.get("requested_amount") or 0) > elig["maximum_requested_amount"]:
        review_flags.append("requested_amount_above_program_cap")

    # 7. Income verification
    if not application.get("income_verified", False):
        reason_codes.append("AA03")

    # 8. Debt to income
    dti = application.get("dti")
    if dti is not None:
        if dti > elig["maximum_dti"]:
            reason_codes.append("AA02")
        elif elig["review_dti_band"][0] <= dti <= elig["review_dti_band"][1]:
            review_flags.append("dti_in_review_band")

    # 9. Credit, with an explicit thin-file path
    score = application.get("credit_score")
    if score is None:
        if elig["no_credit_history_allowed"]:
            review_flags.append("thin_file_manual_review")
        else:
            reason_codes.append("AA01")
    elif score < elig["minimum_credit_score"]:
        reason_codes.append("AA01")
    elif elig["review_credit_band"][0] <= score <= elig["review_credit_band"][1]:
        review_flags.append("credit_in_review_band")

    reason_codes = _dedup(reason_codes)[:MAX_PRINCIPAL_REASONS]

    pricing: dict[str, Any] | None = None
    if reason_codes:
        outcome = DECLINE
    elif review_flags:
        outcome = REVIEW
    else:
        outcome = APPROVE
        pricing = _price(application, policy)

    reasons = [code_text[c] for c in reason_codes]
    return Decision(
        outcome=outcome,
        reason_codes=reason_codes,
        reasons=reasons,
        pricing=pricing,
        review_flags=review_flags,
        policy_version=policy["_version"],
        applicant_ref=ref,
    )
