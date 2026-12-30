"""Decision history. PostgreSQL in production, SQLite for quick local runs."""
from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import JSON, DateTime, Float, String, create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


class Base(DeclarativeBase):
    pass


class Decision(Base):
    __tablename__ = "decisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    applicant: Mapped[dict] = mapped_column(JSON)
    prob_default: Mapped[float] = mapped_column(Float)
    decision: Mapped[str] = mapped_column(String(12), index=True)
    approve_below: Mapped[float] = mapped_column(Float)
    reject_above: Mapped[float] = mapped_column(Float)
    model_version: Mapped[str] = mapped_column(String(12))

    def as_dict(self) -> dict:
        row = {c.name: getattr(self, c.name) for c in self.__table__.columns}
        row["created_at"] = self.created_at.isoformat()
        return row


def normalize_url(url: str) -> str:
    """Hosts hand out postgres:// URLs. SQLAlchemy needs the driver named."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


class DecisionStore:
    def __init__(self, url: str):
        url = normalize_url(url)
        if url.startswith("sqlite"):
            args = {"check_same_thread": False}  # FastAPI runs handlers on several threads
        else:
            args = {"connect_timeout": 5}  # do not hang a visitor on a dead database
        self.engine = create_engine(url, pool_pre_ping=True, connect_args=args)

    def migrate(self) -> None:
        """Brings the database up to date. Does nothing if it already is."""
        config = Config()
        config.set_main_option("script_location", str(MIGRATIONS))
        with self.engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")

    def add(self, **fields) -> int:
        with Session(self.engine) as session:
            row = Decision(**fields)
            session.add(row)
            session.commit()
            return row.id

    def page(self, limit: int, before_id: int | None = None) -> list[dict]:
        """Newest first. Pass the last id you saw to get the next page."""
        query = select(Decision).order_by(Decision.id.desc()).limit(limit)
        if before_id is not None:
            query = query.where(Decision.id < before_id)
        with Session(self.engine) as session:
            return [row.as_dict() for row in session.scalars(query)]

    def summary(self) -> dict:
        query = select(
            Decision.decision, func.count(), func.avg(Decision.prob_default)
        ).group_by(Decision.decision)
        with Session(self.engine) as session:
            return {d: {"count": n, "avg_prob_default": round(float(avg), 4)}
                    for d, n, avg in session.execute(query)}
