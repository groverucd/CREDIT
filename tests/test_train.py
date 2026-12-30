import json

import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from src.ml.export import export_logistic
from src.ml.features import CATEGORICAL, NUMERIC
from src.ml.model import CreditModel
from src.ml.simulate import make_dataset
from src.ml.train import _preprocess, bands, expected_calibration_error
from src.core.config import Settings


def test_exported_model_matches_scikit_learn(tmp_path):

    X, y, _ = make_dataset(3000, seed=3)
    pipeline = make_pipeline(_preprocess(), LogisticRegression(max_iter=1000)).fit(X, y)
    path = tmp_path / "model.json"
    path.write_text(json.dumps(export_logistic(pipeline, X)))
    ours = CreditModel(str(path))
    p = [ours.score_features(f).prob_default for f in X.to_dict("records")]
    assert p == pytest.approx(pipeline.predict_proba(X)[:, 1], abs=1e-9)


def test_calibration_error():
    y = np.array([0] * 80 + [1] * 20)
    assert expected_calibration_error(y, np.full(100, 0.2), bins=1) == pytest.approx(0)
    assert expected_calibration_error(y, np.full(100, 0.5), bins=1) == pytest.approx(0.3)


def test_simulation_is_repeatable_and_consistent():
    a, b = make_dataset(500, seed=1)[0], make_dataset(500, seed=1)[0]
    assert a.equals(b)
    assert (a.loc[a.delinq_2yrs > 0, "ever_delinquent"] == 1).all()
    assert list(a.columns) == NUMERIC + CATEGORICAL


def test_bands_cover_everyone():
    p = np.array([0.05, 0.15, 0.6, 0.02])
    result = bands(np.array([0, 0, 1, 0]), p, Settings())
    assert sum(band["share"] for band in result.values()) == pytest.approx(1)
