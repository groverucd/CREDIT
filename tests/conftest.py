import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from src.api.server import create_app
from src.core.config import Settings
from src.db import Base, DecisionStore

ADMIN = {"X-Admin-Key": "test-key"}


@pytest.fixture
def database_url(tmp_path):
    """CI sets TEST_DATABASE_URL to a real PostgreSQL. Locally this uses SQLite."""
    url = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{tmp_path}/test.db")
    store = DecisionStore(url)
    with store.engine.begin() as connection:
        Base.metadata.drop_all(connection)
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
    store.engine.dispose()
    return url


@pytest.fixture
def make_client(database_url):
    clients = []

    def make(**overrides):
        options = {"database_url": database_url, "admin_key": "test-key", **overrides}
        client = TestClient(create_app(Settings(**options)))
        client.__enter__()  # runs startup, which loads the model
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.__exit__(None, None, None)


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def applicant():
    return {
        "monthly_income": 5000, "monthly_debt": 500, "loan_amount": 10000, "term_months": 36,
        "sub_grade": "B1", "revol_util": 30, "delinq_2yrs": 0, "inquiries_6mo": 1,
        "open_accounts": 5, "public_records": 0, "employment_years": 4,
        "ever_delinquent": False, "major_derogatory": False,
        "home_ownership": "MORTGAGE", "purpose": "car",
    }
