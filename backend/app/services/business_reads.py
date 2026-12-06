from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import AuditLog, LedgerEntry, Product


def product_row(product: Product) -> dict:
    return {"id": product.id, "name": product.name, "unit": product.unit,
            "stock": str(product.stock), "price_paise": product.price_paise}


def business_summary(db: Session) -> dict:
    rows = db.execute(
        select(LedgerEntry.entry_type, func.sum(LedgerEntry.amount_paise), func.count(LedgerEntry.id))
        .group_by(LedgerEntry.entry_type)
    ).all()
    totals = {kind: int(amount) for kind, amount, _count in rows}
    return {
        "scope": "all_time",
        "sales_paise": totals.get("sale", 0),
        "expenses_paise": totals.get("expense", 0),
        "restock_cost_paise": totals.get("restock", 0),
        "transactions": sum(count for _kind, _amount, count in rows),
        "audit_records": db.scalar(select(func.count(AuditLog.id))),
    }
