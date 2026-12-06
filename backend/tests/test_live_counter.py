import asyncio
import json
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi import HTTPException
from google.genai import types
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateSchema, DropSchema

from app.agents import live_counter
from app.api import live
from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.models import AuditLog, LedgerEntry, PendingAction, Product
from app.integrations.gemini_live import counter_tools
from app.schemas.business import ConfirmActionRequest
from app.services.transactions import confirm_action


@pytest.fixture
def counter_db(monkeypatch):
    url = os.environ.get("VYAPARVOICE_TEST_DATABASE_URL")
    schema = None
    if url:
        root = create_engine(url)
        schema = f"counter_test_{uuid4().hex}"
        with root.begin() as conn:
            conn.execute(CreateSchema(schema))
        engine = root.execution_options(schema_translate_map={None: schema})
    else:
        root = engine = create_engine("sqlite://", poolclass=StaticPool,
                                      connect_args={"check_same_thread": False})
    factory = sessionmaker(engine)
    try:
        Base.metadata.create_all(engine)
        with factory.begin() as db:
            db.add(Product(name="Rice", unit="kg", stock=Decimal(50), price_paise=6000))
        monkeypatch.setattr(live_counter, "db_session", factory)
        yield factory
    finally:
        if schema:
            with root.begin() as conn:
                conn.execute(DropSchema(schema, cascade=True))
        root.dispose()


def tool_message(name, call_id, **args):
    return types.LiveServerMessage(tool_call=types.LiveServerToolCall(function_calls=[
        types.FunctionCall(id=call_id, name=name, args=args),
    ]))


def sale(call_id, quantity):
    return tool_message("prepare_sale", call_id, product_name="rice", quantity=quantity, unit="kg")


def turn_complete():
    return types.LiveServerMessage(server_content=types.LiveServerContent(turn_complete=True))


class RecordingSocket:
    def __init__(self):
        self.events = []

    async def send_json(self, message):
        self.events.append(message)

    def last(self, kind):
        return next(event for event in reversed(self.events) if event["type"] == kind)


class Provider:
    def __init__(self):
        self.responses = []
        self.announcements = []

    async def send_tool_response(self, *, function_responses):
        self.responses.extend(item.response for item in function_responses)

    async def send_realtime_input(self, *, text):
        self.announcements.append(text)


def command(action, proposal_id, **extra):
    return json.dumps({"type": action, "proposal_id": proposal_id, **extra})


def test_corrected_counter_sale_rejects_stale_cross_session_and_modified_commands(counter_db):
    async def scenario():
        socket, provider = RecordingSocket(), Provider()
        counter = live_counter.LiveCounter(socket, Settings(_env_file=None))
        outsider = live_counter.LiveCounter(RecordingSocket(), Settings(_env_file=None))
        await counter.handle_model(tool_message("lookup_product", "lookup", product_name="rice"), provider)
        assert provider.responses[-1]["stock"] == "50.000"
        await counter.handle_model(sale("first", "5"), provider)
        first_id = counter.proposal.id
        first_token = counter.proposal.token
        assert "confirmation_token" not in provider.responses[-1]
        assert first_id not in str(provider.responses)
        await counter.handle_command(command("confirm", first_id))
        assert "readback" in socket.events[-1]["message"]
        counter.record_audio()
        await counter.handle_model(turn_complete(), provider)
        assert counter.proposal.ready
        await counter.handle_model(types.LiveServerMessage(voice_activity=types.VoiceActivity(
            voice_activity_type=types.VoiceActivityType.ACTIVITY_START
        )), provider)
        assert socket.events[-1]["status"] == "correcting"
        await counter.handle_model(types.LiveServerMessage(voice_activity=types.VoiceActivity(
            voice_activity_type=types.VoiceActivityType.ACTIVITY_END
        )), provider)
        await counter.handle_model(sale("corrected", "3"), provider)
        second_id = counter.proposal.id
        second_token = counter.proposal.token
        await counter.handle_model(sale("corrected", "3"), provider)
        assert provider.responses[-1]["status"] == "ignored"
        assert counter.proposal.id == second_id
        await counter.handle_model(turn_complete(), provider)
        await counter.handle_command(command("confirm", second_id))
        assert "readback" in socket.events[-1]["message"]
        counter.record_audio()
        await counter.handle_model(turn_complete(), provider)
        await counter.handle_command(command("confirm", first_id))
        assert socket.last("counter_error")["type"] == "counter_error"
        await outsider.handle_command(command("confirm", second_id))
        assert outsider.socket.last("counter_error")["type"] == "counter_error"
        await counter.handle_command(command("confirm", second_id, quantity=99))
        assert socket.events[-1]["type"] == "counter_error"
        with counter_db() as db:
            req = ConfirmActionRequest(confirmation_token=second_token, idempotency_key="legacy-bypass", confirmed=True)
            with pytest.raises(HTTPException, match="Invalid confirmation token"):
                confirm_action(db, req)
            assert db.scalars(select(LedgerEntry)).all() == []
        await counter.handle_model(tool_message("confirm_sale", "forbidden", proposal_id=second_id), provider)
        assert provider.responses[-1]["status"] == "rejected"
        await counter.handle_command(command("confirm", second_id), provider)
        receipt = socket.last("counter_receipt")["receipt"]
        assert receipt["amount_paise"] == 18000
        assert receipt["audit"]["confirmation_method"] == "counter_button"
        assert receipt["stock_after"] == "47.000"
        assert "stock_after=47.000" in provider.announcements[-1]
        await counter.handle_model(tool_message("lookup_product", "lookup-after-sale", product_name="rice"), provider)
        assert provider.responses[-1]["stock"] == "47.000"
        await counter.handle_command(command("confirm", second_id))
        assert socket.last("counter_receipt")["receipt"] == receipt
        assert socket.last("counter_receipt")["replayed"] is True
        with counter_db() as db:
            retry = ConfirmActionRequest(
                confirmation_token=second_token,
                idempotency_key=f"live-sale-{second_id}",
                confirmed=True,
            )
            assert confirm_action(db, retry, live_session_id=counter.id) == receipt
            rows = db.scalars(select(LedgerEntry)).all()
            audit = db.scalars(select(AuditLog)).one()
            assert len(rows) == 1 and rows[0].quantity == Decimal(3)
            assert db.scalars(select(Product)).one().stock == Decimal(47)
            assert audit.id == receipt["audit"]["id"]
            assert audit.details["live_session_id"] == counter.id
            old = db.scalar(select(PendingAction).where(PendingAction.confirmation_token == first_token))
            assert old.status == "cancelled"
    asyncio.run(scenario())


@pytest.mark.parametrize("quantity, unit, expected", [
    ("75", "kg", "Only"),
    ("3", "piece", "quantity in kg"),
    ("", "kg", "Which product"),
])
def test_counter_clarifies_without_mutation(counter_db, quantity, unit, expected):
    async def scenario():
        counter = live_counter.LiveCounter(RecordingSocket(), Settings(_env_file=None))
        provider = Provider()
        await counter.handle_model(
            tool_message("prepare_sale", "attempt", product_name="Rice", quantity=quantity, unit=unit), provider
        )
        assert provider.responses[-1]["status"] == "clarification_required"
        assert expected in provider.responses[-1]["message"]
        assert not counter.proposal
        with counter_db() as db:
            assert db.scalars(select(PendingAction)).all() == []
    asyncio.run(scenario())


def test_counter_expires_and_cancels_without_recording(counter_db):
    async def scenario():
        counter = live_counter.LiveCounter(RecordingSocket(), Settings(_env_file=None))
        provider = Provider()
        await counter.handle_model(sale("expired", "3"), provider)
        proposal_id = counter.proposal.id
        with counter_db.begin() as db:
            db.scalars(select(PendingAction)).one().expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        counter.record_audio()
        await counter.handle_model(turn_complete(), provider)
        await counter.handle_command(command("confirm", proposal_id))
        assert counter.socket.last("counter_update")["message"] == "Confirmation expired"
        await counter.handle_model(sale("cancel", "2"), provider)
        await counter.handle_command(command("cancel", counter.proposal.id))
        assert counter.socket.last("counter_update")["status"] == "cancelled"
        with counter_db() as db:
            assert db.scalars(select(LedgerEntry)).all() == []
            assert db.scalars(select(AuditLog)).all() == []
    asyncio.run(scenario())


def test_websocket_separates_provider_tools_from_browser_confirmation(client, monkeypatch, counter_db):
    class StreamingProvider(Provider):
        def __init__(self):
            super().__init__()
            self.queue = asyncio.Queue()

        async def send_realtime_input(self, *, audio=None, text=None):
            if text:
                await super().send_realtime_input(text=text)
                return
            assert audio.mime_type == "audio/pcm;rate=16000"
            await self.queue.put(sale("spoken-sale", "3"))
            await self.queue.put(types.LiveServerMessage(server_content=types.LiveServerContent(
                model_turn=types.Content(parts=[types.Part(inline_data=types.Blob(
                    data=b"\x00\x01", mime_type="audio/pcm;rate=24000"
                ))])
            )))
            await self.queue.put(turn_complete())

        async def receive(self):
            while True:
                event = await self.queue.get()
                yield event
                if event.server_content and event.server_content.turn_complete:
                    return

    @asynccontextmanager
    async def connect(_settings, *, counter, language):
        assert counter and language == "auto"
        yield StreamingProvider()

    monkeypatch.setattr(live, "connect_live", connect)
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "test-project")
    get_settings.cache_clear()
    with client.websocket_connect("/api/voice/counter", headers={"origin": "http://localhost:8080"}) as socket:
        assert socket.receive_json()["type"] == "ready"
        socket.send_bytes(b"\x00" * 640)
        draft = socket.receive_json()
        assert draft["type"] == "counter_proposal"
        assert "confirmation_token" not in draft
        assert socket.receive_json()["name"] == "tool"
        assert socket.receive_bytes() == b"\x00\x01"
        assert socket.receive_json()["type"] == "turn_complete"
        assert socket.receive_json()["type"] == "counter_review"
        assert socket.receive_json()["type"] == "counter_usage"
        socket.send_text(command("confirm", draft["proposal_id"]))
        assert socket.receive_json()["type"] == "counter_receipt"


@pytest.mark.parametrize("language", ["auto", "en", "hi", "te"])
def test_only_read_and_prepare_tools_are_declared(language):
    expected = {"lookup_product", "list_inventory", "prepare_sale", "lookup_completed_sale"}
    if language == "auto":
        expected.add("set_conversation_language")
    assert {tool.name for tool in counter_tools(language)[0].function_declarations} == expected


@pytest.mark.parametrize("language", ["en", "hi", "te"])
def test_inventory_list_reads_catalogue_and_does_not_prepare_or_execute(counter_db, language):
    with counter_db.begin() as db:
        db.add_all(Product(name=f"Product {number}", unit="piece", stock=number, price_paise=150)
                   for number in range(9))

    async def scenario():
        socket, provider = RecordingSocket(), Provider()
        counter = live_counter.LiveCounter(socket, Settings(_env_file=None), language)
        await counter.handle_model(tool_message("list_inventory", "page1"), provider)
        first = provider.responses[-1]
        assert socket.last("counter_inventory")["products"] == first["products"]
        assert len(first["products"]) == 8 and first["next_offset"] == 8
        await counter.handle_model(tool_message("list_inventory", "page2", offset=8), provider)
        second = provider.responses[-1]
        assert second["next_offset"] is None
        reported = {row["product_id"]: row for row in first["products"] + second["products"]}
        with counter_db() as db:
            products = db.scalars(select(Product)).all()
            assert set(reported) == {row.id for row in products}
            for product in products:
                assert reported[product.id]["stock"] == str(product.stock)
                assert reported[product.id]["unit_price_paise"] == product.price_paise
            assert db.scalars(select(PendingAction)).all() == []
            assert db.scalars(select(LedgerEntry)).all() == []
            assert db.scalars(select(AuditLog)).all() == []
        assert counter.proposal is None

    asyncio.run(scenario())


@pytest.mark.parametrize("name, language", [
    (" Rice ", "en"), ("Chawal", "hi"), ("चावल", "hi"), ("Biyyam", "te"), ("బియ్యం", "te"),
])
def test_multilingual_lookup_preparation_and_quantity_correction(counter_db, name, language):
    async def scenario():
        socket, provider = RecordingSocket(), Provider()
        counter = live_counter.LiveCounter(socket, Settings(_env_file=None), language)
        await counter.handle_model(tool_message("lookup_product", "lookup", product_name=name), provider)
        product = provider.responses[-1]
        assert product["status"] == "found"
        assert (product["product_name"], product["stock"], product["unit_price_paise"]) == ("Rice", "50.000", 6000)

        await counter.handle_model(
            tool_message("prepare_sale", "initial", product_name=name, quantity="5", unit="kg"), provider,
        )
        first = counter.proposal
        assert first.action["product_id"] == product["product_id"]
        await counter.handle_model(
            tool_message("prepare_sale", "corrected", product_name=name, quantity="3", unit="kg"), provider,
        )
        corrected = counter.proposal
        assert corrected.id != first.id
        assert corrected.action["product_id"] == product["product_id"]
        assert corrected.action["amount_paise"] == 18000
        await counter.handle_command(command("confirm", first.id))
        await counter.handle_command(command("confirm", corrected.id))
        with counter_db() as db:
            assert db.scalars(select(LedgerEntry)).all() == []
        counter.record_audio()
        await counter.handle_model(turn_complete(), provider)
        await counter.handle_command(command("confirm", corrected.id))
        await counter.handle_model(
            tool_message("prepare_sale", "repeat-alias", product_name=name, quantity="3", unit="kg"), provider,
        )
        assert provider.responses[-1]["status"] == "already_completed"
        with counter_db() as db:
            assert db.scalars(select(LedgerEntry)).one().amount_paise == 18000
            assert db.scalars(select(Product)).one().stock == Decimal(47)
    asyncio.run(scenario())


def test_ambiguous_alias_lists_real_varieties_and_requires_selection(counter_db):
    with counter_db.begin() as db:
        db.add_all([
            Product(name="Basmati Rice", unit="kg", stock=20, price_paise=9000),
            Product(name="Sona Masoori Rice", unit="kg", stock=7, price_paise=7000),
            Product(name="Royal Rice", unit="kg", stock=9, price_paise=7200),
            Product(name="Rice Flour", unit="kg", stock=12, price_paise=5000),
            Product(name="Puffed Rice", unit="kg", stock=2, price_paise=4500),
        ])

    async def scenario():
        socket, provider = RecordingSocket(), Provider()
        counter = live_counter.LiveCounter(socket, Settings(_env_file=None), "hi")
        await counter.handle_model(tool_message("lookup_product", "lookup", product_name="चावल"), provider)
        reply = provider.responses[-1]
        options = {row["product_name"]: row for row in reply["options"]}
        assert set(options) == {"Rice", "Basmati Rice", "Sona Masoori Rice", "Royal Rice"}
        assert options["Sona Masoori Rice"]["stock"] == "7.000"
        assert options["Basmati Rice"]["unit_price_paise"] == 9000
        assert all(name in socket.last("counter_update")["message"] for name in options)
        assert "कौन" in reply["message"]
        basmati_id = options["Basmati Rice"]["product_id"]

        await counter.handle_model(
            tool_message("prepare_sale", "unselected", product_name="Biyyam",
                         product_id=basmati_id, quantity="5", unit="kg"), provider,
        )
        assert provider.responses[-1]["status"] == "clarification_required"
        assert counter.proposal is None
        with counter_db() as db:
            assert db.scalars(select(PendingAction)).all() == []

        await counter.handle_model(
            tool_message("prepare_sale", "selected", product_name="బాస్మతి బియ్యం",
                         quantity="5", unit="kg"), provider,
        )
        assert counter.proposal.action["product_id"] == basmati_id
        await counter.handle_model(
            tool_message("prepare_sale", "corrected", product_name="Chawal",
                         product_id=basmati_id, quantity="3", unit="kg"), provider,
        )
        assert counter.proposal.action["product_id"] == basmati_id
        assert counter.proposal.action["amount_paise"] == 27000

        await counter.handle_model(
            tool_message("prepare_sale", "exact-generic-row", product_name="Rice",
                         product_id=options["Rice"]["product_id"], quantity="3", unit="kg"), provider,
        )
        assert counter.proposal.action["product_id"] == options["Rice"]["product_id"]
        with counter_db() as db:
            assert db.scalars(select(LedgerEntry)).all() == []
    asyncio.run(scenario())


@pytest.mark.parametrize(("language", "language_name"), [("en", "English"), ("hi", "Hindi"), ("te", "Telugu")])
def test_language_lock_and_spoken_duplicate_never_post_again(counter_db, language, language_name):
    async def scenario():
        socket, provider = RecordingSocket(), Provider()
        counter = live_counter.LiveCounter(socket, Settings(_env_file=None))
        await counter.handle_model(tool_message("set_conversation_language", "language", language=language), provider)
        await counter.handle_model(tool_message("set_conversation_language", "switch",
                                                language="hi" if language == "en" else "en"), provider)
        assert provider.responses[-1]["language"] == language_name
        await counter.handle_model(sale("first", "3"), provider)
        first_id = counter.proposal.id
        await counter.handle_model(tool_message("confirm_sale", "attempt"), provider)
        assert provider.responses[-1]["status"] == "rejected"
        with counter_db() as db:
            assert db.scalars(select(LedgerEntry)).all() == []
        counter.record_audio()
        await counter.handle_model(turn_complete(), provider)
        await counter.handle_command(command("confirm", first_id), provider)
        original = socket.last("counter_receipt")["receipt"]
        assert f"Speak only {language_name}" in provider.announcements[-1]
        await counter.handle_model(tool_message("lookup_completed_sale", "repeat"), provider)
        assert socket.last("counter_receipt")["receipt"] == original
        assert provider.responses[-1]["status"] == "already_completed"
        assert provider.responses[-1]["total_rupees"] == "180.00"
        await counter.handle_model(sale("same-without-new-intent", "3.00"), provider)
        assert counter.proposal is None
        assert provider.responses[-1]["status"] == "already_completed"
        await counter.handle_model(tool_message("prepare_sale", "new", product_name="Rice",
                                                quantity="3", unit="kg", another_sale=True), provider)
        assert counter.proposal and counter.proposal.id != first_id
        await counter.handle_command(command("cancel", counter.proposal.id), provider)
        assert f"Speak only {language_name}" in provider.announcements[-1]
        assert "Sale cancelled" in provider.announcements[-1]
        with counter_db() as db:
            ledger = db.scalars(select(LedgerEntry)).one()
            assert ledger.amount_paise == original["amount_paise"] == 18000
            assert db.scalars(select(Product)).one().stock == Decimal(47)
            assert db.scalars(select(AuditLog)).one().id == original["audit"]["id"]
    asyncio.run(scenario())
