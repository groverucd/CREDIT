"""Settings read from environment variables, with defaults that work locally."""
import os
from dataclasses import dataclass, field


def _env(name: str, default: str):
    return field(default_factory=lambda: os.environ.get(name, default))


def _env_float(name: str, default: str):
    return field(default_factory=lambda: float(os.environ.get(name, default)))


def _env_int(name: str, default: str):
    return field(default_factory=lambda: int(os.environ.get(name, default)))


@dataclass(frozen=True)
class Settings:
    model_path: str = _env("MODEL_FILE", "models/credit_model.json")
    metrics_path: str = _env("METRICS_PATH", "models/metrics.json")
    database_url: str = _env("DATABASE_URL", "sqlite:///equilibrai.db")
    approve_below: float = _env_float("APPROVE_BELOW", "0.10")
    reject_above: float = _env_float("REJECT_ABOVE", "0.25")
    admin_key: str = _env("ADMIN_KEY", "")
    cerebras_api_key: str = _env("CEREBRAS_API_KEY", "")
    cerebras_model: str = _env("CEREBRAS_MODEL", "gpt-oss-120b")
    show_chat: str = _env("SHOW_CHAT", "no")  # "yes" puts the chat button on the page
    score_limit_per_minute: int = _env_int("SCORE_LIMIT_PER_MINUTE", "60")
    chat_limit_per_minute: int = _env_int("CHAT_LIMIT_PER_MINUTE", "10")

    def __post_init__(self):
        if not 0.0 < self.approve_below < self.reject_above < 1.0:
            raise ValueError("Thresholds must satisfy 0 < approve < reject < 1")
