"""Puts the model's own numbers into words.

Each reason is one term of the model's sum, so the reasons are the actual
calculation and not a guess about it.
"""
from src.ml.model import Score

MIN_EFFECT = 0.10  # smaller pushes barely move the result, so leave them out

LABELS = {
    "payment_to_income": lambda f: f"Loan payment is {f['payment_to_income']:.1f}% of income",
    "dti": lambda f: f"Existing debt is {f['dti']:.1f}% of income",
    "sub_grade_num": lambda f: "Credit grade",
    "revol_util": lambda f: f"Credit utilization is {f['revol_util']:.0f}%",
    "delinq_2yrs": lambda f: f"Delinquencies in the last 2 years: {f['delinq_2yrs']}",
    "inquiries_6mo": lambda f: f"Credit inquiries in the last 6 months: {f['inquiries_6mo']}",
    "open_accounts": lambda f: f"Open accounts: {f['open_accounts']}",
    "public_records": lambda f: f"Public records: {f['public_records']}",
    "employment_years": lambda f: f"Years employed: {f['employment_years']}",
    "ever_delinquent": lambda f: "Has been delinquent before" if f["ever_delinquent"]
    else "Never delinquent",
    "major_derogatory": lambda f: "Major derogatory mark" if f["major_derogatory"]
    else "No major derogatory marks",
    "home_ownership": lambda f: f"Home: {f['home_ownership'].lower()}",
    "purpose": lambda f: f"Purpose: {f['purpose'].replace('_', ' ')}",
}


def explain(score: Score, limit: int = 6) -> list[dict]:
    """Biggest pushes first, each compared with an average applicant."""
    ranked = sorted(score.effects.items(), key=lambda item: -abs(item[1]))
    return [
        {"feature": name, "text": LABELS[name](score.features),
         "direction": "raises" if effect > 0 else "lowers", "effect": round(effect, 3)}
        for name, effect in ranked if abs(effect) >= MIN_EFFECT
    ][:limit]
