"""Turns a probability of default into a lending decision.

The model predicts risk. This file decides what to do about it. Keeping the
two apart means the cutoffs can change without retraining.
"""


def decide(prob_default: float, approve_below: float, reject_above: float) -> str:
    if not 0.0 <= prob_default <= 1.0:
        raise ValueError(f"prob_default must be between 0 and 1, got {prob_default}")
    if prob_default <= approve_below:
        return "APPROVE"
    if prob_default < reject_above:
        return "CONDITIONAL"
    return "REJECT"
