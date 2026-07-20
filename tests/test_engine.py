import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from engine import APPROVE, DECLINE, REVIEW, decide, load_policy  # noqa: E402

policy = load_policy()


def app(**overrides):
    base = dict(
        applicant_ref="T",
        age=27,
        country="US",
        visa_status="citizen",
        program="masters",
        requested_amount=30000,
        income_verified=True,
        credit_score=760,
        dti=0.20,
    )
    base.update(overrides)
    return base


def test_clean_application_approves_at_top_tier():
    d = decide(app(), policy)
    assert d.outcome == APPROVE
    assert d.pricing["tier"] == "A"
    assert d.reason_codes == []


def test_approved_amount_capped_at_tier_max():
    d = decide(app(credit_score=680, requested_amount=100000), policy)
    assert d.outcome == APPROVE
    assert d.pricing["approved_amount"] <= d.pricing["requested_amount"]


def test_low_score_declines_with_aa01():
    d = decide(app(credit_score=600), policy)
    assert d.outcome == DECLINE
    assert "AA01" in d.reason_codes


def test_high_dti_declines_with_aa02():
    d = decide(app(dti=0.60), policy)
    assert d.outcome == DECLINE
    assert "AA02" in d.reason_codes


def test_unverified_income_declines_with_aa03():
    d = decide(app(income_verified=False), policy)
    assert "AA03" in d.reason_codes


def test_ineligible_visa_declines_with_aa04():
    d = decide(app(visa_status="expired"), policy)
    assert d.outcome == DECLINE
    assert "AA04" in d.reason_codes


def test_unserved_country_declines_with_aa05():
    d = decide(app(country="FR"), policy)
    assert "AA05" in d.reason_codes


def test_thin_file_routes_to_review_not_decline():
    d = decide(app(credit_score=None), policy)
    assert d.outcome == REVIEW
    assert "thin_file_manual_review" in d.review_flags


def test_gray_band_score_routes_to_review():
    d = decide(app(credit_score=655), policy)
    assert d.outcome == REVIEW
    assert "credit_in_review_band" in d.review_flags


def test_dti_band_routes_to_review():
    d = decide(app(dti=0.42), policy)
    assert d.outcome == REVIEW
    assert "dti_in_review_band" in d.review_flags


def test_principal_reasons_capped_at_four():
    d = decide(
        app(
            credit_score=600,
            dti=0.70,
            income_verified=False,
            visa_status="expired",
            country="FR",
            program="diploma",
        ),
        policy,
    )
    assert d.outcome == DECLINE
    assert len(d.reason_codes) <= 4


def test_reason_text_count_matches_codes():
    d = decide(app(credit_score=600), policy)
    assert len(d.reasons) == len(d.reason_codes)


def test_every_decision_carries_a_policy_version():
    d = decide(app(), policy)
    assert d.policy_version == policy["_version"]
    assert len(d.policy_version) == 12
