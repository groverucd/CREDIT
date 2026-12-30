import pytest
from sqlalchemy import inspect

from src.db import Base, DecisionStore
from src.ml.drift import drift_report, population_stability
from src.ml.model import CreditModel
from src.ml.simulate import make_dataset
from tests.conftest import ADMIN


@pytest.fixture(scope="module")
def bins():
    return CreditModel("models/credit_model.json").training_bins


@pytest.fixture(scope="module")
def applicants():
    return make_dataset(1500, seed=55)[0].to_dict("records")


def test_identical_distributions_have_no_drift():
    assert population_stability([1, 2, 3, 4], [1.5, 2.5, 3.5], [0.25] * 4) == pytest.approx(0)


def test_similar_applicants_are_stable(bins, applicants):
    assert drift_report(applicants, bins)["status"] == "stable"


def test_a_change_in_applicants_is_caught(bins, applicants):
    changed = [{**a, "revol_util": min(100, a["revol_util"] + 35)} for a in applicants]
    report = drift_report(changed, bins)
    assert report["status"] == "shifted"
    assert report["features"][0]["name"] == "revol_util"


def test_drift_waits_for_enough_data(client, applicant):
    client.post("/score", json=applicant)
    report = client.get("/monitoring/drift", headers=ADMIN).json()
    assert report["status"] == "not enough data"
    assert client.get("/monitoring/drift").status_code == 401


def test_public_stats_hide_applicants(client, applicant):
    client.post("/score", json=applicant)
    body = client.get("/stats").json()
    assert body["applications_scored"] == 1
    assert set(body) == {"applications_scored", "by_decision"}


def test_migrations_match_the_models(database_url):
    """Fails if someone changes db.py and forgets to write a migration."""
    store = DecisionStore(database_url)
    store.migrate()
    store.migrate()  # running twice is safe
    live = {c["name"]: c["nullable"] for c in inspect(store.engine).get_columns("decisions")}
    table = Base.metadata.tables["decisions"]
    assert live == {c.name: c.nullable for c in table.columns}
    live_indexes = {i["name"] for i in inspect(store.engine).get_indexes("decisions")}
    assert live_indexes == {i.name for i in table.indexes}
    store.engine.dispose()
