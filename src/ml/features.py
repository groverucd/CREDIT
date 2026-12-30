"""Turns raw applicant answers into model features.

Training and the live API both use this file, so a feature cannot mean one
thing in training and something else in production.
"""
from src.core.loans import APR_BY_GRADE, monthly_payment

HOME_OWNERSHIP = ("RENT", "MORTGAGE", "OWN", "OTHER")
PURPOSES = (
    "credit_card", "debt_consolidation", "car", "home_improvement",
    "medical", "small_business", "other",
)

NUMERIC = [
    "sub_grade_num", "dti", "payment_to_income", "revol_util", "delinq_2yrs",
    "inquiries_6mo", "open_accounts", "public_records", "employment_years",
    "ever_delinquent", "major_derogatory",
]
CATEGORICAL = ["home_ownership", "purpose"]
FEATURES = NUMERIC + CATEGORICAL


def sub_grade_to_number(sub_grade: str) -> int:
    """A1 -> 1, A2 -> 2, ..., G5 -> 35. Higher means riskier."""
    letter, digit = sub_grade[0], int(sub_grade[1])
    return "ABCDEFG".index(letter) * 5 + digit


def build_features(a: dict) -> dict:
    """a holds the raw applicant fields defined by Application in schemas.py."""
    payment = monthly_payment(a["loan_amount"], a["term_months"], APR_BY_GRADE[a["sub_grade"][0]])
    income = a["monthly_income"]
    return {
        "sub_grade_num": sub_grade_to_number(a["sub_grade"]),
        "dti": 100 * a["monthly_debt"] / income,
        "payment_to_income": 100 * payment / income,
        "revol_util": a["revol_util"],
        "delinq_2yrs": a["delinq_2yrs"],
        "inquiries_6mo": a["inquiries_6mo"],
        "open_accounts": a["open_accounts"],
        "public_records": a["public_records"],
        "employment_years": a["employment_years"],
        "ever_delinquent": int(a["ever_delinquent"] or a["delinq_2yrs"] > 0),
        "major_derogatory": int(a["major_derogatory"]),
        "home_ownership": a["home_ownership"],
        "purpose": a["purpose"],
    }
