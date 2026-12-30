"""What the API accepts and returns. Bad input is rejected here with a 422."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.core.loans import MAX_LOAN
from src.ml.features import HOME_OWNERSHIP, PURPOSES


class Application(BaseModel):
    model_config = ConfigDict(extra="forbid")

    monthly_income: float = Field(gt=0, le=1_000_000)
    monthly_debt: float = Field(ge=0, le=1_000_000)
    loan_amount: float = Field(gt=0, le=MAX_LOAN)
    term_months: Literal[36, 60] = 36
    sub_grade: str = Field(pattern=r"^[A-G][1-5]$")
    revol_util: float = Field(ge=0, le=100)
    delinq_2yrs: int = Field(ge=0, le=50)
    inquiries_6mo: int = Field(ge=0, le=50)
    open_accounts: int = Field(ge=0, le=200)
    public_records: int = Field(ge=0, le=50)
    employment_years: int = Field(ge=0, le=60)
    ever_delinquent: bool = False
    major_derogatory: bool = False
    home_ownership: Literal[HOME_OWNERSHIP]
    purpose: Literal[PURPOSES]


class Reason(BaseModel):
    feature: str
    text: str
    direction: Literal["raises", "lowers"]
    effect: float  # change in log-odds versus an average applicant


class ScoreResult(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    id: int | None  # None when the decision could not be saved
    prob_default: float
    decision: Literal["APPROVE", "CONDITIONAL", "REJECT"]
    monthly_payment: float
    dti: float
    payment_to_income: float
    reasons: list[Reason]
    max_approved_loan: int | None  # None when no loan size would be approved
    model_version: str


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]  # visitors cannot send system instructions
    content: str = Field(min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=20)
