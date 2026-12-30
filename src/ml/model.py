"""Scores an applicant and shows exactly why, using plain arithmetic.

The deployed model is a logistic regression, which is a weighted sum. Training
exports the weights to a readable JSON file, so the server does not need
scikit-learn or pandas, and never has to unpickle a file (a pickle can run code).
tests/test_train.py checks that this file and scikit-learn give the same answers.
"""
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

from src.ml.features import build_features


@dataclass(frozen=True)
class Score:
    prob_default: float
    features: dict
    effects: dict[str, float]  # feature -> push on the log-odds, versus an average applicant


class CreditModel:
    def __init__(self, path: str):
        raw = Path(path).read_bytes()
        self.version = hashlib.sha256(raw).hexdigest()[:12]  # changes whenever the model does
        spec = json.loads(raw)
        self.average_log_odds: float = spec["average_log_odds"]
        self.numeric: dict = spec["numeric"]
        self.categorical: dict = spec["categorical"]
        self.training_bins: dict = spec["training_bins"]

    def score_features(self, f: dict) -> Score:
        effects = {n: w["weight"] * (f[n] - w["mean"]) / w["std"] for n, w in self.numeric.items()}
        effects |= {n: levels[f[n]] for n, levels in self.categorical.items()}
        log_odds = self.average_log_odds + sum(effects.values())
        return Score(1 / (1 + math.exp(-log_odds)), f, effects)

    def score(self, applicant: dict) -> Score:
        return self.score_features(build_features(applicant))
