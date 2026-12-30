"""Checks that the shipped model behaves sensibly, not just that it runs."""
import json
from pathlib import Path

import numpy as np
import pytest

from src.ml.model import CreditModel
from src.ml.simulate import make_dataset
from src.ml.train import evaluate


@pytest.fixture(scope="module")
def model():
    return CreditModel("models/credit_model.json")


@pytest.mark.parametrize("field, safer, riskier", [
    ("loan_amount", 5_000, 35_000),
    ("monthly_debt", 200, 2_500),
    ("sub_grade", "A1", "F3"),
    ("revol_util", 10, 95),
    ("delinq_2yrs", 0, 3),
    ("major_derogatory", False, True),
])
def test_riskier_input_raises_the_score(model, applicant, field, safer, riskier):
    low = model.score({**applicant, field: safer})
    high = model.score({**applicant, field: riskier})
    assert high.prob_default > low.prob_default


def test_grades_are_ordered(model, applicant):
    scores = [model.score({**applicant, "sub_grade": f"{g}3"}).prob_default for g in "ABCDEFG"]
    assert scores == sorted(scores)


def test_quality_on_fresh_applicants(model):
    """New seed, so these applicants were never used in training."""
    X, y, _ = make_dataset(6000, seed=991)
    p = np.array([model.score_features(f).prob_default for f in X.to_dict("records")])
    result = evaluate(y, p)
    assert result["auc"] > 0.70
    assert result["calibration_error"] < 0.03


def test_published_metrics_describe_the_chosen_model():
    metrics = json.loads(Path("models/metrics.json").read_text())
    best = min(metrics["validation"], key=lambda k: metrics["validation"][k]["brier"])
    assert metrics["chosen_model"] == best
