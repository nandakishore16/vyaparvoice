from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from secrets import token_urlsafe

from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.db.models import (
    Product, PendingAction, LedgerEntry, AuditLog
)
from app.schemas.business import (
    PrepareActionRequest, ConfirmActionRequest
)


def clarify(message: str) -> dict:
    return {
        "status": "clarification_required",
        "message": message,
        "executed": False,
    }


def receipt(entry: LedgerEntry) -> dict:
    return {
        "status": "executed",
        "executed": True,
        "transaction_id": entry.id,
        "action_type": entry.entry_type,
        "amount_paise": entry.amount_paise,
        "description": entry.description,
        "quantity": (
            str(entry.quantity)
            if entry.quantity is not None else None
        ),
        "created_at": entry.created_at.isoformat(),
    }


def prepare_action(
    db: Session, request: PrepareActionRequest
) -> dict:
    action = request.action_type
    payload = {"action_type": action}

    if action in ("sale", "restock"):
        if not request.product_name:
            return clarify("Which product?")

        if request.quantity is None:
            return clarify("What quantity?")

        products = db.scalars(
            select(Product).where(
                func.lower(Product.name)
                == request.product_name.strip().lower()
            )
        ).all()

        if len(products) != 1:
            return clarify(
                "Product not found or ambiguous. "
                "Please specify an exact catalogue product."
            )

        product = products[0]
        quantity = request.quantity

        if product.unit == "piece" and quantity % 1 != 0:
            return clarify("Enter a whole number of pieces.")

        if action == "sale":
            if product.stock < quantity:
                return clarify(
                    f"Only {product.stock} "
                    f"{product.unit} available."
                )

            exact_amount = quantity * product.price_paise

            if exact_amount != exact_amount.to_integral_value():
                return clarify(
                    "Quantity produces a fractional paise amount."
                )

            amount = int(exact_amount)

            if amount <= 0:
                return clarify("Product price must be positive.")

            if (
                request.amount_paise is not None
                and request.amount_paise != amount
            ):
                return clarify(
                    "Requested amount differs from catalogue price."
                )

            description = (
                f"Sell {quantity} {product.unit} "
                f"of {product.name}"
            )

        else:
            if request.amount_paise is None:
                return clarify("What is the total purchase cost?")

            amount = request.amount_paise
            description = (
                f"Restock {quantity} {product.unit} "
                f"of {product.name}"
            )

        payload.update({
            "product_id": product.id,
            "product_name": product.name,
            "quantity": str(quantity),
            "unit": product.unit,
            "unit_price_paise": product.price_paise,
            "amount_paise": amount,
            "description": description,
        })

    elif action == "expense":
        if request.amount_paise is None:
            return clarify("What is the expense amount?")

        if not request.description or not request.description.strip():
            return clarify("What was the expense for?")

        payload.update({
            "amount_paise": request.amount_paise,
            "description": request.description.strip(),
        })

    token = token_urlsafe(32)

    pending = PendingAction(
        action_type=action,
        payload=payload,
        confirmation_token=token,
        status="pending",
        expires_at=(
            datetime.now(timezone.utc)
            + timedelta(minutes=10)
        ),
    )

    db.add(pending)
    db.commit()

    amount_text = (
        Decimal(payload["amount_paise"]) / Decimal(100)
    )

    return {
        "status": "awaiting_confirmation",
        "executed": False,
        "confirmation_token": token,
        "action": payload,
        "message": (
            f'{payload["description"]}. '
            f'Total INR {amount_text:.2f}. Confirm?'
        ),
        "expires_at": pending.expires_at.isoformat(),
    }


def confirm_action(
    db: Session, request: ConfirmActionRequest
) -> dict:
    try:
        pending = db.scalar(
            select(PendingAction)
            .where(
                PendingAction.confirmation_token
                == request.confirmation_token
            )
            .with_for_update()
        )

        if pending is None:
            raise HTTPException(404, "Invalid confirmation token")

        existing = db.scalar(
            select(LedgerEntry).where(
                LedgerEntry.idempotency_key
                == request.idempotency_key
            )
        )

        if existing:
            if existing.action_id != pending.id:
                raise HTTPException(
                    409, "Idempotency key already used"
                )
            return receipt(existing)

        if pending.status != "pending":
            raise HTTPException(
                409, "Action is no longer pending"
            )

        if pending.expires_at <= datetime.now(timezone.utc):
            raise HTTPException(409, "Confirmation expired")

        payload = pending.payload
        product_id = payload.get("product_id")
        quantity = None

        if product_id:
            product = db.scalar(
                select(Product)
                .where(Product.id == product_id)
                .with_for_update()
            )

            if product is None:
                raise HTTPException(409, "Product unavailable")

            quantity = Decimal(payload["quantity"])

            if product.unit != payload["unit"]:
                raise HTTPException(
                    409, "Product unit changed. Prepare again."
                )

            if pending.action_type == "sale":
                if product.stock < quantity:
                    raise HTTPException(
                        409, "Insufficient stock"
                    )

                if (
                    product.price_paise
                    != payload["unit_price_paise"]
                ):
                    raise HTTPException(
                        409, "Price changed. Prepare again."
                    )

                product.stock -= quantity

            elif pending.action_type == "restock":
                product.stock += quantity

        entry = LedgerEntry(
            entry_type=pending.action_type,
            amount_paise=payload["amount_paise"],
            description=payload["description"],
            product_id=product_id,
            quantity=quantity,
            action_id=pending.id,
            idempotency_key=request.idempotency_key,
        )

        db.add(entry)
        db.flush()

        db.add(AuditLog(
            actor="sandbox-merchant",
            action=pending.action_type,
            details={
                "transaction_id": entry.id,
                "action_id": pending.id,
                "payload": payload,
            },
            idempotency_key=request.idempotency_key,
        ))

        pending.status = "executed"

        db.commit()
        db.refresh(entry)

        return receipt(entry)

    except Exception:
        db.rollback()
        raise


def cancel_action(db: Session, token: str) -> dict:
    pending = db.scalar(
        select(PendingAction)
        .where(PendingAction.confirmation_token == token)
        .with_for_update()
    )

    if pending is None:
        raise HTTPException(404, "Invalid confirmation token")

    if pending.status != "pending":
        raise HTTPException(409, "Action is no longer pending")

    pending.status = "cancelled"
    db.commit()

    return {"status": "cancelled", "executed": False}
