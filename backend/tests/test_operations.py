import asyncio
from datetime import datetime, timedelta, timezone
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateSchema, DropSchema

from app.api import operations
from app.core.config import Settings
from app.db.base import Base
from app.db.models import AuditLog, LedgerEntry, PendingAction, Product

TOKEN = "local-fixture-only-" + "x" * 25
HEADERS = {"Authorization": "Bearer " + TOKEN}


@pytest.fixture
def operations_site(monkeypatch):
    url = os.environ.get("VYAPARVOICE_TEST_DATABASE_URL")
    schema = None
    if url:
        root = create_engine(url)
        schema = f"operations_test_{uuid4().hex}"
        with root.begin() as connection:
            connection.execute(CreateSchema(schema))
        engine = create_engine(root.url.update_query_dict({"options": f"-csearch_path={schema}"}))
    else:
        root = engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as db, db.begin():
            product = Product(name="Rice", unit="kg", stock=3, price_paise=6107)
            pending = PendingAction(action_type="sale", payload={"private": "fixture-private"},
                                    confirmation_token="fixture-confirmation-token", status="confirmed",
                                    expires_at=datetime.now(timezone.utc) + timedelta(minutes=2))
            db.add_all([product, pending])
            db.flush()
            db.add(LedgerEntry(entry_type="sale", amount_paise=12214, description="fixture-customer",
                               product_id=product.id, action_id=pending.id, quantity=2, idempotency_key="fixture-key"))
            db.add(AuditLog(action="sale", actor="fixture-actor", details={"private": "fixture-private"},
                            idempotency_key="fixture-key"))

        def db_override():
            with Session(engine) as db:
                yield db

        monkeypatch.setattr(operations, "get_settings", lambda: Settings(_env_file=None, operations_token=TOKEN))
        operations.app.dependency_overrides[operations.get_db] = db_override
        yield TestClient(operations.app), engine
    finally:
        operations.app.dependency_overrides.pop(operations.get_db, None)
        engine.dispose()
        if schema:
            with root.begin() as connection:
                connection.execute(DropSchema(schema, cascade=True))
        root.dispose()


def test_operations_authentication_and_privacy(operations_site):
    client, engine = operations_site
    assert client.get("/inventory").status_code == 401
    assert client.get("/inventory", headers=HEADERS).json()["products"][0]["stock"] == "3.000"
    assert client.get("/audit", headers=HEADERS).json()["confirmed_actions"] == {"sale": 1}
    for path in ("/audit", "/sales", "/performance", "/economics"):
        answer = client.get(path, headers=HEADERS)
        assert answer.status_code == 200
        assert "fixture-" not in answer.text
    assert client.get("/audit?days=0", headers=HEADERS).status_code == 422
    for path in ("/inventory", "/sales", "/actions/confirm", "/customers", "/sessions"):
        assert client.post(path, json={"confirmed": True}, headers=HEADERS).status_code in {404, 405}
    with Session(engine) as db:
        assert db.scalar(select(Product)).stock == 3
        assert len(db.scalars(select(LedgerEntry)).all()) == 1


def test_postgresql_operations_transaction_is_read_only(operations_site):
    _, engine = operations_site
    if engine.dialect.name != "postgresql":
        pytest.skip("PostgreSQL-specific read-only transaction enforcement")
    from sqlalchemy.exc import DBAPIError

    with Session(engine) as db:
        operations.read_only(None, db)
        with pytest.raises(DBAPIError) as denied:
            db.execute(text("UPDATE products SET stock=stock+1"))
        assert denied.value.orig.sqlstate == "25006"


def test_adk_dispatches_authenticated_database_reads(operations_site):
    pytest.importorskip("google.adk")
    from google.adk.models.base_llm import BaseLlm
    from google.adk.models.llm_response import LlmResponse
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types
    from enterprise_agent.agent import build_agent

    client, _ = operations_site

    def get(path, params):
        response = client.get("/" + path, params=params, headers=HEADERS)
        assert response.status_code == 200
        return response.json()

    class RequestedTools(BaseLlm):
        async def generate_content_async(self, llm_request, stream=False):
            if any(part.function_response for content in llm_request.contents for part in content.parts or []):
                yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text="Fixture completed.")]))
            else:
                calls = [
                    ("get_inventory", {"product_name": "Chawal"}), ("find_low_stock", {"threshold": 4}),
                    ("get_sales_summary", {}), ("review_audit", {"days": 7}),
                    ("get_operational_metrics", {}), ("get_inference_economics", {}),
                ]
                yield LlmResponse(content=types.Content(role="model", parts=[
                    types.Part.from_function_call(name=name, args=args) for name, args in calls
                ]))

    async def query():
        sessions = InMemorySessionService()
        session = await sessions.create_session(app_name="test_ops", user_id="fixture-manager")
        async with Runner(agent=build_agent(get, model=RequestedTools(model="fixture")),
                          app_name="test_ops", session_service=sessions) as runner:
            return {
                result.name: result.response
                async for event in runner.run_async(user_id="fixture-manager", session_id=session.id,
                                                    new_message=types.Content(role="user", parts=[types.Part(text="Review this shop")]))
                for result in event.get_function_responses()
            }

    rows = asyncio.run(query())
    assert rows["get_inventory"]["products"][0]["price_paise"] == 6107
    assert rows["find_low_stock"]["products"][0]["stock"] == "3.000"
    assert rows["get_sales_summary"]["sales_paise"] == 12214
    assert rows["review_audit"]["confirmed_actions"] == {"sale": 1}
    assert rows["get_operational_metrics"]["shop_workflow_counts"] == {"confirmed": 1}
    assert rows["get_inference_economics"]["successful_sales"] == 1
    assert len(rows) == 6
