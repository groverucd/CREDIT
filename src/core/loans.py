"""Loan arithmetic."""
from collections.abc import Callable

# Illustrative interest rates by grade. These are not real lender rates.
APR_BY_GRADE = {"A": 0.08, "B": 0.12, "C": 0.16, "D": 0.20, "E": 0.24, "F": 0.28, "G": 0.32}

MAX_LOAN = 50_000
LOAN_STEP = 100


def monthly_payment(principal: float, months: int, apr: float) -> float:
    """Fixed monthly payment that pays off a loan. apr is a decimal (0.12 = 12%)."""
    if principal < 0 or months <= 0 or apr < 0:
        raise ValueError("principal and apr must be >= 0, and months must be > 0")
    if apr == 0:
        return principal / months
    rate = apr / 12
    return principal * rate / (1 - (1 + rate) ** -months)


def largest_approved_loan(risk_at: Callable[[int], float], approve_below: float) -> int | None:
    """The biggest loan, in $100 steps, that would still be approved.

    A bigger loan always means more risk, so this can binary search: about 9
    checks instead of 500. Returns None if even the smallest loan is too risky.
    """
    low, high = 0, MAX_LOAN // LOAN_STEP
    while low < high:
        middle = (low + high + 1) // 2
        if risk_at(middle * LOAN_STEP) <= approve_below:
            low = middle
        else:
            high = middle - 1
    return low * LOAN_STEP or None
