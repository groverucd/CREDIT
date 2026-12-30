"""Writes a trained logistic regression pipeline as a small JSON file."""
import numpy as np
import pandas as pd

from src.ml.features import CATEGORICAL, NUMERIC


def training_bins(X: pd.DataFrame) -> dict:
    """Where training values fell, so live traffic can be compared with it later."""
    bins = {}
    for name in NUMERIC:
        edges = np.unique(np.quantile(X[name], np.linspace(0, 1, 11)[1:-1])).tolist()
        counts = np.bincount(np.searchsorted(edges, X[name], side="left"), minlength=len(edges) + 1)
        bins[name] = {"edges": edges, "shares": (counts / len(X)).tolist()}
    return bins


def export_logistic(pipeline, X_train: pd.DataFrame) -> dict:
    preprocess, model = pipeline[0], pipeline[-1]
    scaler, encoder = preprocess.named_transformers_["num"], preprocess.named_transformers_["cat"]
    weights = model.coef_[0]

    numeric = {
        name: {"weight": float(weights[i]), "mean": float(scaler.mean_[i]),
               "std": float(scaler.scale_[i])}
        for i, name in enumerate(NUMERIC)
    }
    # Measure each category against the average applicant, so an effect of zero
    # means "typical" for every feature.
    average = float(model.intercept_[0])
    categorical, position = {}, len(NUMERIC)
    for name, levels in zip(CATEGORICAL, encoder.categories_):
        raw = {level: float(weights[position + i]) for i, level in enumerate(levels)}
        typical = float(X_train[name].map(raw).mean())
        categorical[name] = {level: w - typical for level, w in raw.items()}
        average += typical
        position += len(levels)
    return {"average_log_odds": average, "numeric": numeric, "categorical": categorical,
            "training_bins": training_bins(X_train)}
