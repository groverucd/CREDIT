"""Creates synthetic loan applicants.

No real people are in this data. Every applicant gets a hidden credit quality
that drives several fields at once, so someone with a poor grade also tends to
have high utilization. Repayment is then a weighted coin flip: two identical
applicants can have different outcomes, as in real life.
"""
import numpy as np
import pandas as pd

from src.ml.features import HOME_OWNERSHIP, PURPOSES, build_features

PURPOSE_EFFECT = {"small_business": 0.45, "medical": 0.15, "other": 0.10, "car": -0.20}


def simulate_applicants(n: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    quality = rng.normal(size=n)  # hidden: never given to the model

    grade_num = np.clip(np.round(13 - 6 * quality + rng.normal(0, 4, n)), 1, 35).astype(int)
    income = np.clip(rng.lognormal(8.6, 0.45, n), 1200, 40000)
    delinq = rng.poisson(np.exp(-1.7 - 0.6 * quality))
    return pd.DataFrame({
        "monthly_income": income.round(2),
        "monthly_debt": (income * np.clip(rng.beta(2.2, 8, n) - 0.02 * quality, 0, 0.8)).round(2),
        "loan_amount": np.clip(rng.lognormal(9.2, 0.6, n), 1000, 40000).round(-2),
        "term_months": rng.choice([36, 60], n, p=[0.7, 0.3]),
        "sub_grade": ["ABCDEFG"[(g - 1) // 5] + str((g - 1) % 5 + 1) for g in grade_num],
        "revol_util": np.clip(48 - 14 * quality + rng.normal(0, 20, n), 0, 100).round(1),
        "delinq_2yrs": delinq,
        "inquiries_6mo": rng.poisson(np.exp(-0.2 - 0.25 * quality)),
        "open_accounts": 1 + rng.poisson(9, n),
        "public_records": rng.poisson(np.exp(-2.5 - 0.5 * quality)),
        "employment_years": rng.integers(0, 11, n),
        "ever_delinquent": (delinq > 0) | (rng.random(n) < 0.25),
        "major_derogatory": rng.random(n) < 1 / (1 + np.exp(2.6 + 0.8 * quality)),
        "home_ownership": rng.choice(HOME_OWNERSHIP, n, p=[0.42, 0.45, 0.11, 0.02]),
        "purpose": rng.choice(PURPOSES, n, p=[0.22, 0.45, 0.06, 0.09, 0.05, 0.05, 0.08]),
    })


def true_default_probability(f: pd.DataFrame) -> np.ndarray:
    """The rule that generates outcomes. The model has to rediscover it."""
    log_odds = (
        -3.9
        + 0.055 * f.sub_grade_num
        + 0.020 * f.dti
        + 0.050 * f.payment_to_income
        + 0.008 * f.revol_util
        + 0.60 * (f.revol_util > 85)
        + 0.35 * f.delinq_2yrs.clip(upper=3)
        + 0.12 * f.inquiries_6mo.clip(upper=6)
        + 0.30 * f.public_records.clip(upper=2)
        + 0.55 * f.major_derogatory
        - 0.03 * f.employment_years
        + 0.70 * ((f.dti > 30) & (f.payment_to_income > 10))
        + f.purpose.map(PURPOSE_EFFECT).fillna(0.0)
    )
    return (1 / (1 + np.exp(-log_odds))).to_numpy()


def make_dataset(n: int, seed: int) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """Returns features, outcomes (1 = defaulted) and the true probabilities."""
    applicants = simulate_applicants(n, seed)
    features = pd.DataFrame([build_features(row) for row in applicants.to_dict("records")])
    p_true = true_default_probability(features)
    outcomes = (np.random.default_rng(seed + 1).random(n) < p_true).astype(int)
    return features, outcomes, p_true
