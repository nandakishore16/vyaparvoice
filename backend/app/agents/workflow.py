from __future__ import annotations

from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Product
from app.integrations.gemini import extract_intent
from app.schemas.business import PrepareActionRequest
from app.services.transactions import prepare_action, clarify


class AgentState(TypedDict, total=False):
    text: str
    intent: dict
    validated: bool
    result: dict
    steps: list[str]


def run_workflow(text: str, db: Session) -> dict:

    def understand(state: AgentState) -> dict:
        products = db.scalars(select(Product)).all()

        catalogue = [
            {
                "name": p.name,
                "unit": p.unit,
                "price_paise": p.price_paise,
            }
            for p in products
        ]

        intent = extract_intent(state["text"], catalogue)

        return {
            "intent": intent.model_dump(),
            "steps": ["understand"],
        }

    def validate(state: AgentState) -> dict:
        intent = state["intent"]
        action = intent.get("action_type")

        def reject(message: str) -> dict:
            return {
                "validated": False,
                "result": clarify(message),
                "steps": ["understand", "validate", "clarify"],
            }

        if action == "unknown":
            return reject(
                intent.get("clarification")
                or "Please specify a sale, expense or restock."
            )

        if intent.get("clarification"):
            return reject(intent["clarification"])

        if action in ("sale", "restock"):
            name = intent.get("product_name")

            product = db.scalar(
                select(Product).where(Product.name == name)
            )

            if product is None:
                return reject("Which catalogue product?")

            if intent.get("unit") != product.unit:
                return reject(
                    f"Please specify quantity in {product.unit}."
                )

        try:
            PrepareActionRequest.model_validate({
                key: value
                for key, value in intent.items()
                if key in PrepareActionRequest.model_fields
            })
        except ValidationError:
            return reject("Please clarify the quantity or amount.")

        return {
            "validated": True,
            "steps": ["understand", "validate"],
        }

    def prepare(state: AgentState) -> dict:
        intent = state["intent"]

        request = PrepareActionRequest.model_validate({
            key: value
            for key, value in intent.items()
            if key in PrepareActionRequest.model_fields
        })

        result = prepare_action(db, request)

        next_step = (
            "confirm"
            if result["status"] == "awaiting_confirmation"
            else "clarify"
        )

        return {
            "result": result,
            "steps": ["understand", "validate", next_step],
        }

    graph = StateGraph(AgentState)

    graph.add_node("understand", understand)
    graph.add_node("validate", validate)
    graph.add_node("prepare", prepare)

    graph.add_edge(START, "understand")
    graph.add_edge("understand", "validate")

    graph.add_conditional_edges(
        "validate",
        lambda state: "prepare" if state["validated"] else "stop",
        {"prepare": "prepare", "stop": END},
    )

    graph.add_edge("prepare", END)

    workflow = graph.compile()
    output = workflow.invoke({"text": text})

    return {
        **output["result"],
        "workflow_steps": output["steps"],
        "intent": output["intent"],
    }
