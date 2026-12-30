"""The web API. create_app() builds it, so tests can pass their own settings."""
import json
import logging
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError

from src.api.ratelimit import RateLimiter
from src.api.schemas import Application, ChatRequest, ScoreResult
from src.core.config import Settings
from src.core.loans import largest_approved_loan
from src.core.policy import decide
from src.core.reasons import explain
from src.db import DecisionStore
from src.ml.drift import drift_report
from src.ml.features import build_features
from src.ml.model import CreditModel

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("equilibrai")

CEREBRAS_URL = "https://api.cerebras.ai/v1/chat/completions"
DRIFT_WINDOW = 500
CHAT_PROMPT = (
    "You are the helper on a credit scoring demo site. Explain credit terms simply and "
    "briefly. The model was trained on synthetic data. Give general education only, "
    "never financial advice, and never promise a lending outcome."
)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.model = CreditModel(settings.model_path)
        app.state.store = DecisionStore(settings.database_url)
        try:
            app.state.store.migrate()
        except SQLAlchemyError:
            log.exception("Database unavailable at startup; scoring will run without history")
        log.info("Model %s loaded", app.state.model.version)
        yield
        app.state.store.engine.dispose()

    app = FastAPI(title="EquilibrAI Credit Scoring API", version="3.0.0", lifespan=lifespan)
    score_limit = RateLimiter(settings.score_limit_per_minute)
    chat_limit = RateLimiter(settings.chat_limit_per_minute)

    def caller(request: Request) -> str:
        return request.client.host if request.client else "unknown"

    def require_admin(x_admin_key: str = Header(default="")):
        if not settings.admin_key:
            raise HTTPException(503, "Decision history is turned off. Set ADMIN_KEY to use it.")
        if not secrets.compare_digest(x_admin_key.encode(), settings.admin_key.encode()):
            raise HTTPException(401, "Missing or wrong X-Admin-Key header")

    @app.get("/", include_in_schema=False)
    def root():
        return RedirectResponse("/ui/")

    @app.get("/health")
    def health(request: Request):
        return {"status": "ok", "model_version": request.app.state.model.version,
                "database": request.app.state.store.engine.dialect.name}

    @app.get("/model_info")
    def model_info(request: Request):
        return {
            "model_version": request.app.state.model.version,
            "show_chat": settings.show_chat == "yes" and bool(settings.cerebras_api_key),
            "thresholds": {"approve_below": settings.approve_below,
                           "reject_above": settings.reject_above},
            **json.loads(Path(settings.metrics_path).read_text()),
        }

    @app.post("/score", response_model=ScoreResult)
    def score(application: Application, request: Request):
        score_limit.check(caller(request))
        applicant = application.model_dump()
        model = request.app.state.model
        result = model.score(applicant)
        prob, features = result.prob_default, result.features
        decision = decide(prob, settings.approve_below, settings.reject_above)
        max_loan = largest_approved_loan(
            lambda amount: model.score({**applicant, "loan_amount": amount}).prob_default,
            settings.approve_below)
        try:
            saved_id = request.app.state.store.add(
                applicant=applicant, prob_default=prob, decision=decision,
                approve_below=settings.approve_below, reject_above=settings.reject_above,
                model_version=model.version)
        except SQLAlchemyError:
            # The visitor still gets an answer. id=None shows it was not recorded.
            log.exception("Could not save decision")
            saved_id = None
        payment = features["payment_to_income"] / 100 * application.monthly_income
        return ScoreResult(
            id=saved_id, prob_default=round(prob, 4), decision=decision,
            monthly_payment=round(payment, 2), dti=round(features["dti"], 2),
            payment_to_income=round(features["payment_to_income"], 2),
            reasons=explain(result), max_approved_loan=max_loan, model_version=model.version)

    @app.get("/stats")
    def stats(request: Request):
        """Public totals. No applicant details."""
        try:
            groups = request.app.state.store.summary()
        except SQLAlchemyError:
            raise HTTPException(503, "Statistics are unavailable right now")
        return {"applications_scored": sum(g["count"] for g in groups.values()),
                "by_decision": {name: g["count"] for name, g in groups.items()}}

    @app.get("/decisions", dependencies=[Depends(require_admin)])
    def decisions(request: Request, limit: int = Query(20, ge=1, le=100),
                  before_id: int | None = Query(None, ge=1)):
        rows = request.app.state.store.page(limit, before_id)
        return {"items": rows, "next_before_id": rows[-1]["id"] if len(rows) == limit else None}

    @app.get("/decisions/summary", dependencies=[Depends(require_admin)])
    def decision_summary(request: Request):
        return request.app.state.store.summary()

    @app.get("/monitoring/drift", dependencies=[Depends(require_admin)])
    def drift(request: Request):
        """Compares the last 500 applicants with the training data."""
        rows = request.app.state.store.page(DRIFT_WINDOW)
        return drift_report([build_features(r["applicant"]) for r in rows],
                            request.app.state.model.training_bins)

    @app.post("/api/ai-chat")
    async def ai_chat(body: ChatRequest, request: Request):
        chat_limit.check(caller(request))
        if not settings.cerebras_api_key:
            raise HTTPException(503, "Chat is not configured")
        payload = {
            "model": settings.cerebras_model,
            "temperature": 0.2,
            "reasoning_effort": "low",
            "max_completion_tokens": 1000,  # includes the model's hidden reasoning
            "messages": [{"role": "system", "content": CHAT_PROMPT},
                         *(m.model_dump() for m in body.messages)],
        }
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    CEREBRAS_URL, json=payload,
                    headers={"Authorization": f"Bearer {settings.cerebras_api_key}"})
                response.raise_for_status()
                reply = response.json()["choices"][0]["message"]["content"]
                if not reply:
                    raise ValueError("The provider sent an empty reply")
                return {"reply": reply}
        except (httpx.HTTPError, KeyError, IndexError, ValueError):
            log.exception("Chat provider failed")  # details stay in our logs
            raise HTTPException(502, "The assistant is unavailable right now")

    app.mount("/ui", StaticFiles(directory="web", html=True), name="ui")
    return app


load_dotenv()
app = create_app()
