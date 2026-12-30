"""Trains three candidate models, picks one and writes models/.

Run:  python -m src.ml.train

Selection uses the validation set. The test set is touched once, at the end,
to report how the candidates do on applicants none of them has seen.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.core.config import Settings
from src.core.policy import decide
from src.ml.export import export_logistic
from src.ml.features import CATEGORICAL, FEATURES, NUMERIC
from src.ml.simulate import make_dataset


def expected_calibration_error(y, p, bins: int = 10) -> float:
    """Average gap between predicted and actual default rates, over equal-sized groups."""
    groups = np.array_split(np.argsort(p), bins)
    return float(sum(len(g) / len(p) * abs(p[g].mean() - y[g].mean()) for g in groups))


def evaluate(y, p) -> dict:
    return {
        "auc": round(float(roc_auc_score(y, p)), 4),
        "brier": round(float(brier_score_loss(y, p)), 4),
        "calibration_error": round(expected_calibration_error(y, p), 4),
    }


def _preprocess():
    return ColumnTransformer([
        ("num", StandardScaler(), NUMERIC),
        ("cat", OneHotEncoder(handle_unknown="error"), CATEGORICAL),
    ])


def candidates() -> dict:
    forest = dict(n_estimators=200, min_samples_leaf=25, random_state=42, n_jobs=-1)
    return {
        "logistic_regression": make_pipeline(_preprocess(), LogisticRegression(max_iter=1000)),
        "random_forest_balanced": make_pipeline(
            _preprocess(), RandomForestClassifier(class_weight="balanced", **forest)),
        "random_forest_calibrated": CalibratedClassifierCV(
            make_pipeline(_preprocess(), RandomForestClassifier(**forest)), method="isotonic", cv=5),
    }


def bands(y, p, settings: Settings) -> dict:
    """How many test applicants land in each decision, and how many of them default."""
    decisions = np.array([decide(x, settings.approve_below, settings.reject_above) for x in p])
    return {
        d: {"share": round(float((decisions == d).mean()), 3),
            "default_rate": round(float(y[decisions == d].mean()), 3)}
        for d in ("APPROVE", "CONDITIONAL", "REJECT") if (decisions == d).any()
    }


def train(n: int = 40_000, seed: int = 7) -> tuple[object, dict, object]:
    settings = Settings()
    X, y, p_true = make_dataset(n, seed)
    X_dev, X_test, y_dev, y_test, _, p_test = train_test_split(
        X, y, p_true, test_size=0.2, random_state=seed, stratify=y)
    X_train, X_val, y_train, y_val = train_test_split(
        X_dev, y_dev, test_size=0.25, random_state=seed, stratify=y_dev)

    fitted = {name: model.fit(X_train, y_train) for name, model in candidates().items()}
    validation = {k: evaluate(y_val, m.predict_proba(X_val)[:, 1]) for k, m in fitted.items()}
    chosen = min(validation, key=lambda k: validation[k]["brier"])
    model = fitted[chosen]

    importance = permutation_importance(
        model, X_test, y_test, scoring="roc_auc", n_repeats=5, random_state=seed)
    top = sorted(zip(FEATURES, importance.importances_mean), key=lambda t: -t[1])
    metrics = {
        "data": "synthetic",
        "rows": {"train": len(X_train), "validation": len(X_val), "test": len(X_test)},
        "default_rate": round(float(y.mean()), 4),
        "chosen_model": chosen,
        "validation": validation,
        "test": {k: evaluate(y_test, m.predict_proba(X_test)[:, 1]) for k, m in fitted.items()},
        "best_possible_test": evaluate(y_test, p_test),
        "decision_bands": bands(y_test, model.predict_proba(X_test)[:, 1], settings),
        "feature_importance": [{"name": k, "auc_drop": round(float(v), 4)} for k, v in top],
    }
    return model, metrics, X_train


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=40_000)
    parser.add_argument("--out", default="models")
    args = parser.parse_args()
    model, metrics, X_train = train(args.rows)
    if metrics["chosen_model"] != "logistic_regression":
        # The server only knows how to add up weights. A forest winning would be
        # worth knowing about, so stop instead of quietly shipping second best.
        raise SystemExit(f"{metrics['chosen_model']} won. src/ml/model.py cannot serve it yet.")
    out = Path(args.out)
    out.mkdir(exist_ok=True)
    (out / "credit_model.json").write_text(
        json.dumps(export_logistic(model, X_train), indent=1) + "\n")
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
