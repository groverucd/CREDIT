import pytest

from src.api.ratelimit import RateLimiter
from src.core.config import Settings
from src.core.loans import monthly_payment
from src.core.policy import decide
from src.db import normalize_url
from src.ml.features import build_features, sub_grade_to_number


@pytest.mark.parametrize("prob, expected", [
    (0.0, "APPROVE"), (0.10, "APPROVE"), (0.1001, "CONDITIONAL"),
    (0.2499, "CONDITIONAL"), (0.25, "REJECT"), (1.0, "REJECT"),
])
def test_policy_boundaries(prob, expected):
    assert decide(prob, 0.10, 0.25) == expected


@pytest.mark.parametrize("prob", [-0.01, 1.01, float("nan")])
def test_policy_rejects_impossible_probabilities(prob):
    with pytest.raises(ValueError):
        decide(prob, 0.10, 0.25)


def test_thresholds_must_be_ordered():
    with pytest.raises(ValueError):
        Settings(approve_below=0.5, reject_above=0.2)


def test_monthly_payment_matches_known_value():
    # $10,000 at 12% over 36 months is a textbook $332.14.
    assert monthly_payment(10_000, 36, 0.12) == pytest.approx(332.14, abs=0.01)


def test_monthly_payment_without_interest():
    assert monthly_payment(3600, 36, 0) == 100


def test_sub_grades_run_from_1_to_35():
    assert sub_grade_to_number("A1") == 1
    assert sub_grade_to_number("B1") == 6
    assert sub_grade_to_number("G5") == 35


def test_recent_delinquency_always_counts_as_ever_delinquent(applicant):
    applicant.update(delinq_2yrs=1, ever_delinquent=False)
    assert build_features(applicant)["ever_delinquent"] == 1


def test_normalize_url():
    assert normalize_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_url("postgresql://h/db") == "postgresql+psycopg://h/db"
    assert normalize_url("sqlite:///x.db") == "sqlite:///x.db"


def test_rate_limiter_blocks_then_recovers():
    now = [0.0]
    limiter = RateLimiter(limit=2, window_seconds=60, clock=lambda: now[0])
    limiter.check("a")
    limiter.check("a")
    with pytest.raises(Exception, match="Too many requests"):
        limiter.check("a")
    limiter.check("b")  # other callers are unaffected
    now[0] = 61
    limiter.check("a")
