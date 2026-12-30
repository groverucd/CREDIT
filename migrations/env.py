"""Alembic entry point. The app passes in a live connection (see DecisionStore.migrate)."""
from alembic import context

from src.db import Base

context.configure(connection=context.config.attributes["connection"], target_metadata=Base.metadata)
with context.begin_transaction():
    context.run_migrations()
