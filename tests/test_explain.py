import math

import pytest

from src.core.loans import MAX_LOAN, largest_approved_loan
from src.core.policy import decide
from src.core.reasons import LABELS, explain
from src.ml.features import FEATURES
from src.ml.model import CreditModel


@pytest.fixture(scope="module")
def model():
    return CreditModel("models/credit_model.json")


def test_effects_add_up_to_the_prediction(model, applicant):
    """The explanation is the calculation: average + effects = this applicant's log-odds."""
    score = model.score(applicant)
    log_odds = math.log(score.prob_default / (1 - score.prob_default))
    assert model.average_log_odds + sum(score.effects.values()) == pytest.approx(log_odds)


def test_every_feature_has_a_label():
    assert set(LABELS) == set(FEATURES)


def test_reasons_are_sorted_and_point_the_right_way(model, applicant):
    applicant.update(delinq_2yrs=3, loan_amount=35_000)
    reasons = explain(model.score(applicant))
    sizes = [abs(r["effect"]) for r in reasons]
    assert sizes == sorted(sizes, reverse=True)
    raises = {r["feature"] for r in reasons if r["direction"] == "raises"}
    assert {"delinq_2yrs", "payment_to_income"} <= raises


def test_largest_loan_is_approved_and_one_step_more_is_not(client, applicant):
    applicant["sub_grade"] = "C2"
    best = client.post("/score", json=applicant).json()["max_approved_loan"]
    assert 0 < best < MAX_LOAN
    at = client.post("/score", json={**applicant, "loan_amount": best}).json()
    above = client.post("/score", json={**applicant, "loan_amount": best + 100}).json()
    assert (at["decision"], above["decision"]) == ("APPROVE", "CONDITIONAL")


@pytest.mark.parametrize("limit", [100, 101, 7_300, 49_900, 50_000])
def test_loan_search_matches_checking_every_amount(limit):
    risk = lambda amount: 0.05 if amount <= limit else 0.5  # noqa: E731
    slow = max(a for a in range(100, MAX_LOAN + 1, 100) if decide(risk(a), 0.1, 0.25) == "APPROVE")
    assert largest_approved_loan(risk, 0.1) == slow


def test_no_loan_is_offered_to_a_very_risky_applicant(client, applicant):
    applicant.update(sub_grade="G5", delinq_2yrs=5, major_derogatory=True, revol_util=99)
    assert client.post("/score", json=applicant).json()["max_approved_loan"] is None
