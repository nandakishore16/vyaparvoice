from __future__ import annotations

import asyncio
import logging
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from time import perf_counter
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from google.genai import types
from pydantic import BaseModel, ConfigDict, Field, UUID4, ValidationError
from sqlalchemy import select

from app.agents.workflow import run_intent_workflow
from app.agents.counter_language import LANGUAGES, Language, localize
from app.db.session import get_db
from app.db.models import Product
from app.schemas.business import ConfirmActionRequest
from app.services.catalogue import matching_products, name_key, select_product
from app.services.transactions import cancel_action, confirm_action
from app.integrations.live_telemetry import LiveTrace, LiveUsage

logger = logging.getLogger(__name__)
db_session = contextmanager(get_db)
class CounterCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["confirm", "cancel"]
    proposal_id: UUID4


class ClientMetric(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["metric"]
    name: Literal["browser_response_estimate", "browser_barge_in_estimate", "browser_event_to_stop",
                  "server_event_to_stop_estimate", "browser_vad_to_stop", "server_vad_to_stop_estimate"]
    ms: float = Field(ge=0, le=60_000, allow_inf_nan=False)


class ClockProbe(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["clock"]
    id: int = Field(ge=0, le=2, strict=True)


class ProductInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_name: str = Field(min_length=1, max_length=150)
    product_id: str | None = Field(default=None, min_length=1, max_length=36)


class InventoryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    offset: int = Field(default=0, ge=0, strict=True)


class SaleInput(ProductInput):
    quantity: str = Field(min_length=1, max_length=24)
    unit: Literal["kg", "litre", "piece"]
    another_sale: bool = False


class CompletedSaleQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_name: str | None = Field(default=None, max_length=150)
    quantity: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=3)
    unit: Literal["kg", "litre", "piece"] | None = None


class LanguageInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    language: Literal["en", "hi", "te"]


def catalogue_product(product):
    return {"product_id": product.id, "product_name": product.name, "unit": product.unit,
            "stock": str(product.stock), "unit_price_paise": product.price_paise}


def catalogue_clarification(matches):
    message = ("Choose a catalogue product: " + ", ".join(row.name for row in matches)
               if matches else "No matching catalogue product.")
    return {"status": "clarification_required", "message": message,
            "options": [catalogue_product(row) for row in matches]}


@dataclass
class Proposal:
    id: str
    token: str
    tool_call_id: str
    action: dict
    expires_at: str
    audio_sent: bool = False
    ready: bool = False


class LiveCounter:
    def __init__(self, socket, settings, language: Language = "auto"):
        self.socket = socket
        self.settings = settings
        self.id = str(uuid4())
        self.proposal: Proposal | None = None
        self.receipts: dict[str, dict] = {}
        self.completed_actions: dict[str, dict] = {}
        self.seen_calls: set[str] = set()
        self.lock = asyncio.Lock()
        self.speaking = False
        self.speech_ended_at: float | None = None
        self.speech_started_at: float | None = None
        self.transaction_started_at: float | None = None
        self.previous_action: dict | None = None
        self.language = "en" if language == "auto" else language
        self.language_locked = language != "auto"
        self.trace = LiveTrace(settings)
        self.usage = LiveUsage(settings)
        self.outcomes: dict[str, int] = {}
        self.client_metrics = 0
        self.clock_probes = set()

    async def emit(self, event: str, **data):
        if data.get("message"):
            data["message"] = localize(data["message"], self.language)
        await self.socket.send_json({"type": event, **data})

    async def metric(self, name, ms, *, operation=None, outcome=None):
        ms = round(ms, 2)
        self.trace.event(name, latency_ms=ms, operation=operation, outcome=outcome)
        await self.emit("counter_metric", name=name, ms=ms, operation=operation, outcome=outcome)

    async def outcome(self, name):
        self.outcomes[name] = self.outcomes.get(name, 0) + 1
        self.trace.event("transaction-outcome", outcome=name)
        await self.emit("counter_outcome", outcome=name, counts=self.outcomes)

    async def announce(self, session, outcome, **facts):
        if session is None:
            return
        details = ", ".join(f"{key}={value}" for key, value in facts.items())
        text = f"VYAPARVOICE_RESULT: {outcome}. Speak only {LANGUAGES[self.language]}. {details}"
        try:
            async with asyncio.timeout(4):
                await session.send_realtime_input(text=text)
        except Exception as error:
            logger.warning("Live counter announcement unavailable (%s)", type(error).__name__)
            self.trace.event("announcement", outcome="unavailable")

    async def db_call(self, operation, fn):
        def execute():
            with db_session() as db:
                return fn(db)

        started = perf_counter()
        outcome = "error"
        try:
            result = await asyncio.to_thread(execute)
            outcome = result.get("status", "ok")
            return result
        finally:
            self.trace.event(operation, outcome=outcome, latency_ms=round((perf_counter() - started) * 1000, 2))

    async def invalidate(self, status: str | None):
        proposal, self.proposal = self.proposal, None
        if proposal is None:
            return
        if status in ("correcting", "replaced"):
            self.previous_action = proposal.action
        if status:
            await self.emit("counter_update", status=status)
        await self.db_call(
            "cancel", lambda db: cancel_action(db, proposal.token, live_session_id=self.id)
        )

    async def close(self):
        try:
            if self.proposal is not None:
                self.outcomes["abandoned"] = self.outcomes.get("abandoned", 0) + 1
                self.trace.event("transaction-outcome", outcome="abandoned")
            await self.invalidate(None)
        except Exception as error:
            logger.warning("Live counter draft cleanup failed (%s)", type(error).__name__)
        finally:
            self.trace.close(model=self.settings.gemini_live_model, language=self.language,
                             outcomes=self.outcomes, usage=self.usage.snapshot())

    async def completed_sale(self, args):
        try:
            query = CompletedSaleQuery.model_validate(args or {})
        except ValidationError:
            return await self.clarification("Please tell me which completed sale you mean.", clear=False)
        matching_ids = None
        if query.product_name and self.completed_actions:
            def resolve(db):
                return {"ids": {row.id for row in matching_products(db, query.product_name)}}

            matching_ids = (await self.db_call("lookup", resolve))["ids"]
        for proposal_id, action in reversed(self.completed_actions.items()):
            if query.product_name and (
                action["product_id"] not in (matching_ids or set())
                and name_key(query.product_name) != name_key(action["product_name"])
            ):
                continue
            if query.quantity is not None and query.quantity != Decimal(action["quantity"]):
                continue
            if query.unit and query.unit != action["unit"]:
                continue
            return await self.completed_result(proposal_id)
        return await self.clarification("There is no matching completed sale in this session.", clear=False)

    async def completed_result(self, proposal_id):
        await self.replay(proposal_id)
        action = self.completed_actions[proposal_id]
        return {"status": "already_completed", "amount_paise": action["amount_paise"],
                "total_rupees": f"{Decimal(action['amount_paise']) / 100:.2f}",
                "product_name": action["product_name"], "quantity": action["quantity"], "unit": action["unit"]}

    async def replay(self, proposal_id):
        await self.emit("counter_receipt", receipt=self.receipts[proposal_id],
                        action=self.completed_actions[proposal_id], replayed=True)
        await self.outcome("duplicate_prevented")

    async def tool(self, call):
        if not call.id or call.id in self.seen_calls:
            return {"status": "ignored", "message": "No new proposal was created."}
        self.seen_calls.add(call.id)
        if call.name == "set_conversation_language":
            try:
                selection = LanguageInput.model_validate(call.args)
            except ValidationError:
                selection = LanguageInput(language="en")
            if not self.language_locked:
                self.language = selection.language
                self.language_locked = True
                await self.emit("counter_language", language=self.language)
            return {"status": "selected", "language": LANGUAGES[self.language]}
        if call.name == "lookup_completed_sale":
            return await self.completed_sale(call.args)
        if call.name == "list_inventory":
            try:
                inventory = InventoryInput.model_validate(call.args or {})
            except ValidationError:
                return {"status": "rejected", "message": "Use the next_offset from the previous inventory response."}

            def inventory_page(db):
                page_size = 8
                rows = db.scalars(select(Product).order_by(Product.name, Product.id)
                                  .offset(inventory.offset).limit(page_size + 1)).all()
                return {"status": "found" if rows else "empty",
                        "products": [catalogue_product(row) for row in rows[:page_size]],
                        "next_offset": inventory.offset + page_size if len(rows) > page_size else None}

            result = await self.db_call("inventory", inventory_page)
            await self.emit("counter_inventory", **result)
            return result
        if call.name == "prepare_sale":
            try:
                sale = SaleInput.model_validate(call.args)
            except ValidationError:
                await self.invalidate("replaced")
                return await self.clarification("Which product, quantity and unit should I use for this sale?")
            await self.invalidate("replaced")
            if self.transaction_started_at is None:
                self.transaction_started_at = self.speech_started_at or perf_counter()
            previous_id = self.previous_action["product_id"] if self.previous_action else None
            latest_id = next(reversed(self.completed_actions), None)

            def prepare(db):
                matches = matching_products(db, sale.product_name)
                product = select_product(matches, sale.product_name, sale.product_id, previous_id)
                if product is None:
                    return catalogue_clarification(matches)
                try:
                    quantity = Decimal(sale.quantity)
                except InvalidOperation:
                    quantity = None
                if latest_id and not sale.another_sale:
                    latest = self.completed_actions[latest_id]
                    if product.id == latest["product_id"] and sale.unit == latest["unit"] and quantity == Decimal(latest["quantity"]):
                        return {"status": "already_completed"}
                return run_intent_workflow(
                    db, intent={"action_type": "sale", "product_name": product.name,
                                "quantity": sale.quantity, "unit": sale.unit},
                    live_session_id=self.id, resolved_product=product,
                )

            result = await self.db_call("prepare", prepare)
            if result["status"] == "already_completed":
                self.transaction_started_at = None
                return await self.completed_result(latest_id)
            if result["status"] != "awaiting_confirmation":
                return await self.clarification(result["message"], result.get("workflow_steps"),
                                                options=result.get("options"))
            self.proposal = Proposal(
                str(uuid4()), result["confirmation_token"], call.id, result["action"], result["expires_at"],
            )
            if self.previous_action and self.previous_action["product_id"] == self.proposal.action["product_id"] and (
                Decimal(self.previous_action["quantity"]) != Decimal(self.proposal.action["quantity"])
            ):
                await self.outcome("quantity_corrected")
            self.previous_action = None
            await self.emit("counter_proposal", proposal_id=self.proposal.id, action=self.proposal.action,
                            expires_at=self.proposal.expires_at, steps=result["workflow_steps"])
            return {"status": result["status"], "action": self.proposal.action,
                    "total_rupees": f"{Decimal(self.proposal.action['amount_paise']) / 100:.2f}"}
        if call.name == "lookup_product":
            try:
                lookup = ProductInput.model_validate(call.args)
            except ValidationError:
                return await self.clarification("Which catalogue product?")

            def product_info(db):
                matches = matching_products(db, lookup.product_name)
                product = select_product(matches, lookup.product_name, lookup.product_id)
                if product is None:
                    return catalogue_clarification(matches)
                return {"status": "found", **catalogue_product(product)}

            result = await self.db_call("lookup", product_info)
            if result["status"] != "found":
                return await self.clarification(result["message"], options=result.get("options"))
            await self.emit("counter_lookup", product=result)
            return result
        return {"status": "rejected", "message": "This tool is unavailable."}

    async def clarification(self, message, steps=None, *, clear=True, options=None):
        extra = {"options": options} if options is not None else {}
        await self.emit("counter_update" if clear else "counter_notice",
                        status="clarification_required", message=message, steps=steps, **extra)
        await self.outcome("clarification_required")
        return {"status": "clarification_required", "message": localize(message, self.language), **extra}

    async def handle_model(self, message, session):
        async with self.lock:
            activity = message.voice_activity
            if activity and activity.voice_activity_type == types.VoiceActivityType.ACTIVITY_START:
                self.speaking = True
                self.speech_started_at = perf_counter()
                self.speech_ended_at = None
                await self.emit("counter_vad", activity="start", server_ms=self.speech_started_at * 1000)
                await self.invalidate("correcting")
            if activity and activity.voice_activity_type == types.VoiceActivityType.ACTIVITY_END:
                self.speaking = False
                self.speech_ended_at = perf_counter()
                await self.emit("counter_vad", activity="end")
            content = message.server_content
            if content and content.interrupted:
                await self.invalidate("correcting")
            cancellation = message.tool_call_cancellation
            if cancellation and self.proposal and self.proposal.tool_call_id in (cancellation.ids or []):
                await self.invalidate("correcting")
            if message.tool_call:
                responses = []
                for call in message.tool_call.function_calls or []:
                    if not call.id or not call.name:
                        continue
                    started = perf_counter()
                    try:
                        result = await self.tool(call)
                    except Exception as error:
                        logger.warning("Live counter tool failed (%s)", type(error).__name__)
                        result = {"status": "unavailable", "message": "The shop database could not complete the request."}
                        await self.emit("counter_error", message=result["message"])
                    allowed = {"prepare_sale", "lookup_product", "list_inventory",
                               "lookup_completed_sale", "set_conversation_language"}
                    await self.metric("tool", (perf_counter() - started) * 1000,
                                      operation=call.name if call.name in allowed else "unsupported",
                                      outcome=result["status"])
                    responses.append(types.FunctionResponse(id=call.id, name=call.name, response=result))
                if responses:
                    async with asyncio.timeout(10):
                        await session.send_tool_response(function_responses=responses)
            if (
                content and content.turn_complete and not content.interrupted
                and self.proposal and self.proposal.audio_sent and not self.speaking
            ):
                self.proposal.ready = True
                await self.emit("counter_review", proposal_id=self.proposal.id)
            if content and content.turn_complete:
                self.usage.turns += 1
            if message.usage_metadata:
                self.usage.add(message.usage_metadata)
                self.trace.event("provider-usage", **self.usage.snapshot())
                await self.emit("counter_usage", usage=self.usage.snapshot())
            elif content and content.turn_complete:
                await self.emit("counter_usage", usage=self.usage.snapshot())

    def record_audio(self):
        if self.proposal and not self.speaking:
            self.proposal.audio_sent = True
        if self.speech_ended_at is None:
            return None
        elapsed = (perf_counter() - self.speech_ended_at) * 1000
        self.speech_ended_at = None
        return elapsed

    async def handle_command(self, text: str, session=None):
        if len(text) > 256:
            await self.emit("counter_error", message="Invalid counter command.")
            return
        try:
            command = CounterCommand.model_validate_json(text)
        except ValidationError:
            try:
                timing = ClientMetric.model_validate_json(text)
            except ValidationError:
                timing = None
            if timing is not None:
                if self.client_metrics < 300:
                    self.client_metrics += 1
                    self.trace.event(timing.name, latency_ms=timing.ms, source="browser")
                return
            try:
                probe = ClockProbe.model_validate_json(text)
            except ValidationError:
                probe = None
            if probe is not None:
                if probe.id not in self.clock_probes:
                    self.clock_probes.add(probe.id)
                    await self.emit("counter_clock", id=probe.id, server_ms=perf_counter() * 1000)
                return
            await self.emit("counter_error", message="Invalid counter command.")
            return

        async with self.lock:
            proposal_id = str(command.proposal_id)
            if command.type == "confirm" and proposal_id in self.receipts:
                await self.replay(proposal_id)
                await self.announce(session, "Sale already recorded",
                                    total_rupees=Decimal(self.receipts[proposal_id]["amount_paise"]) / 100)
                return
            proposal = self.proposal
            if proposal is None or proposal_id != proposal.id:
                await self.emit("counter_error", message="This proposal is stale, already used or from another session.")
                await self.outcome("stale_confirmation")
                return
            try:
                if command.type == "cancel":
                    await self.invalidate(None)
                    self.transaction_started_at = None
                    self.previous_action = None
                    await self.emit("counter_update", status="cancelled")
                    await self.outcome("cancelled")
                    await self.announce(session, "Sale cancelled")
                    return
                if self.speaking or not proposal.ready:
                    await self.emit("counter_error", message="Wait for the latest sale readback before confirming.")
                    return
                request = ConfirmActionRequest(
                    confirmation_token=proposal.token, confirmed=True,
                    idempotency_key=f"live-sale-{proposal.id}",
                )
                result = await self.db_call(
                    "confirm", lambda db: confirm_action(db, request, live_session_id=self.id)
                )
                self.receipts[proposal_id] = result
                self.completed_actions[proposal_id] = proposal.action
                self.proposal = None
                elapsed = (perf_counter() - self.transaction_started_at) * 1000 if self.transaction_started_at else None
                self.transaction_started_at = None
                await self.emit("counter_receipt", receipt=result, action=proposal.action,
                                steps=["confirm", "execute", "inform"])
                await self.outcome("executed")
                if elapsed is not None:
                    await self.metric("transaction", elapsed, outcome="executed")
                await self.announce(
                    session, "Sale recorded", total_rupees=Decimal(result["amount_paise"]) / 100,
                    product_name=proposal.action["product_name"], stock_after=result["stock_after"],
                    stock_unit=proposal.action["unit"],
                )
            except HTTPException as error:
                self.proposal = None
                self.transaction_started_at = None
                await self.emit("counter_update", status="rejected", message=str(error.detail))
                await self.outcome("rejected")
                await self.announce(session, "Sale could not be completed")
            except Exception as error:
                logger.warning("Live counter command failed (%s)", type(error).__name__)
                await self.emit(
                    "counter_error",
                    message="The result is uncertain. Check the ledger before retrying this proposal.",
                )
                await self.outcome("error")
