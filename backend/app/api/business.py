from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.session import get_db
from app.db.models import Product, LedgerEntry, AuditLog
from app.schemas.business import (
    PrepareActionRequest,
    ConfirmActionRequest,
    CancelActionRequest,
)
from app.services.transactions import (
    prepare_action, confirm_action, cancel_action, receipt
)

router = APIRouter()


@router.get("/products")
def products(db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Product).order_by(Product.name)
    ).all()

    return [
        {
            "id": p.id,
            "name": p.name,
            "unit": p.unit,
            "stock": str(p.stock),
            "price_paise": p.price_paise,
        }
        for p in rows
    ]


@router.post("/actions/prepare")
def prepare(
    request: PrepareActionRequest,
    db: Session = Depends(get_db),
):
    return prepare_action(db, request)


@router.post("/actions/confirm")
def confirm(
    request: ConfirmActionRequest,
    db: Session = Depends(get_db),
):
    try:
        return confirm_action(db, request)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, "Transaction conflict. Retry with the same key."
        )


@router.post("/actions/cancel")
def cancel(
    request: CancelActionRequest,
    db: Session = Depends(get_db),
):
    return cancel_action(db, request.confirmation_token)


@router.get("/ledger")
def ledger(db: Session = Depends(get_db)):
    rows = db.scalars(
        select(LedgerEntry)
        .order_by(LedgerEntry.created_at.desc())
        .limit(100)
    ).all()

    return [receipt(entry) for entry in rows]


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    rows = db.execute(
        select(
            LedgerEntry.entry_type,
            func.sum(LedgerEntry.amount_paise),
            func.count(LedgerEntry.id),
        ).group_by(LedgerEntry.entry_type)
    ).all()

    totals = {
        kind: {"amount_paise": int(amount), "count": count}
        for kind, amount, count in rows
    }

    return {
        "scope": "all_time",
        "sales_paise": totals.get("sale", {}).get(
            "amount_paise", 0
        ),
        "expenses_paise": totals.get("expense", {}).get(
            "amount_paise", 0
        ),
        "restock_cost_paise": totals.get("restock", {}).get(
            "amount_paise", 0
        ),
        "transactions": sum(
            value["count"] for value in totals.values()
        ),
        "audit_records": db.scalar(
            select(func.count(AuditLog.id))
        ),
    }
