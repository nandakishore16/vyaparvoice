import hashlib
import json
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app import main
from app.core import reviewer
from app.core.config import Settings
from app.db import session
from app.db.base import Base
from app.db.models import Product

ORIGIN = "https://review.example"
KEYS = ("A" * 36, "B" * 36)


@pytest.fixture
def review_app(monkeypatch):
    root_url = os.environ.get("VYAPARVOICE_TEST_DATABASE_URL")
    if not root_url:
        pytest.skip("Reviewer database locking tests require disposable PostgreSQL schemas")
    root = create_engine(root_url)
    engines = {}
    databases = []
    accounts = {}
    try:
        for index, key in enumerate(KEYS):
            database = f"review_test_{uuid4().hex}"
            role = f"vv_review_{index + 1:02}"
            url = f"postgresql+psycopg://{role}:fixture@/{role}?host=/cloudsql/fixture"
            with root.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
                connection.execute(text(f"CREATE DATABASE {database}"))
            databases.append(database)
            scoped = create_engine(root.url.set(database=database))
            engines[url] = scoped
            Base.metadata.create_all(scoped)
            with scoped.begin() as connection:
                connection.execute(text("CREATE TABLE reviewer_live_budget (id INTEGER PRIMARY KEY, used INTEGER NOT NULL)"))
            with Session(scoped) as db, db.begin():
                db.add(Product(name="Rice", unit="kg", stock=10 + index, price_paise=5000))
            accounts[hashlib.sha256(key.encode()).hexdigest()] = url
        monkeypatch.setattr(reviewer, "reviewer_engine", engines.__getitem__)
        monkeypatch.setattr(session, "reviewer_engine", engines.__getitem__)
        settings = Settings(_env_file=None, app_env="reviewer", reviewer_origin=ORIGIN,
                            reviewer_accounts=json.dumps(accounts), reviewer_live_limit=1)
        monkeypatch.setattr(main, "get_settings", lambda: settings)
        yield main.create_app(), engines, accounts
    finally:
        for scoped in engines.values():
            scoped.dispose()
        with root.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            for database in databases:
                connection.execute(text(f"DROP DATABASE {database}"))
        root.dispose()


def login(app, key):
    client = TestClient(app, base_url=ORIGIN)
    reply = client.post(reviewer.ACCESS_PATH, data={"code": key}, headers={"Origin": ORIGIN},
                        follow_redirects=False)
    assert reply.status_code == 303
    assert "HttpOnly" in reply.headers["set-cookie"]
    assert "Secure" in reply.headers["set-cookie"]
    assert "SameSite=strict" in reply.headers["set-cookie"]
    return client


def test_reviewer_isolates_tokens_and_ledger(review_app):
    app, _, _ = review_app
    assert TestClient(app, base_url=ORIGIN).get("/api/products").status_code == 401
    first, second = [login(app, key) for key in KEYS]
    assert first.get("/api/products").json()[0]["stock"] == "10.000"
    assert second.get("/api/products").json()[0]["stock"] == "11.000"
    draft = {"action_type": "sale", "product_name": "Rice", "quantity": 2}
    assert first.post("/api/actions/prepare", json=draft).status_code == 403
    assert first.get("/api/operations/audit").status_code == 404
    assert first.post("/api/voice/speak", headers={"Origin": ORIGIN}).status_code == 404
    signed = first.post("/api/actions/prepare", json=draft, headers={"Origin": ORIGIN}).json()
    request = {"confirmed": True, "idempotency_key": "review-isolation-test",
               "confirmation_token": signed["confirmation_token"]}
    assert second.post("/api/actions/confirm", json=request, headers={"Origin": ORIGIN}).status_code == 404
    confirmed = first.post("/api/actions/confirm", json=request, headers={"Origin": ORIGIN})
    assert confirmed.status_code == 200
    assert first.post("/api/actions/confirm", json=request, headers={"Origin": ORIGIN}).json() == confirmed.json()
    assert len(first.get("/api/ledger").json()) == 1
    assert second.get("/api/ledger").json() == []
    assert first.get("/api/products").json()[0]["stock"] == "8.000"
    assert second.get("/api/products").json()[0]["stock"] == "11.000"


def test_live_admissions_are_serial_and_persistent(review_app):
    _, _, accounts = review_app
    settings = Settings(_env_file=None, reviewer_origin=ORIGIN, reviewer_accounts=json.dumps(accounts),
                        reviewer_live_limit=1)
    gate = reviewer.ReviewerAccess(None, settings=settings)
    first, second = accounts.values()
    with gate.admit(first) as admitted:
        assert admitted
        with gate.admit(first) as concurrent:
            assert not concurrent
        with gate.admit(second) as independent:
            assert independent
    restarted = reviewer.ReviewerAccess(None, settings=settings)
    with restarted.admit(first) as over_budget:
        assert not over_budget
