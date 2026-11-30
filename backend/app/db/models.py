from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import (
    BigInteger, CheckConstraint, DateTime, ForeignKey,
    JSON, Numeric, String, Text, func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def new_id() -> str:
    return str(uuid4())


class Product(Base):
    __tablename__ = "products"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )
    name: Mapped[str] = mapped_column(
        String(150), unique=True, nullable=False
    )
    unit: Mapped[str] = mapped_column(String(30))
    stock: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), default=Decimal("0")
    )
    price_paise: Mapped[int] = mapped_column(
        BigInteger, default=0
    )

    __table_args__ = (
        CheckConstraint("stock >= 0"),
        CheckConstraint("price_paise >= 0"),
    )


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )
    name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )
    phone: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )


class PendingAction(Base):
    __tablename__ = "pending_actions"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )
    action_type: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict] = mapped_column(JSON)
    confirmation_token: Mapped[str] = mapped_column(
        String(128), unique=True
    )
    status: Mapped[str] = mapped_column(
        String(30), default="pending"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )
    entry_type: Mapped[str] = mapped_column(String(40))
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    description: Mapped[str] = mapped_column(Text)
    product_id: Mapped[str | None] = mapped_column(
        ForeignKey("products.id"), nullable=True
    )
    customer_id: Mapped[str | None] = mapped_column(
        ForeignKey("customers.id"), nullable=True
    )
    quantity: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 3), nullable=True
    )
    action_id: Mapped[str] = mapped_column(
        ForeignKey("pending_actions.id"), unique=True
    )
    idempotency_key: Mapped[str] = mapped_column(
        String(128), unique=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("amount_paise >= 0"),
        CheckConstraint("quantity IS NULL OR quantity > 0"),
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )
    actor: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(100))
    details: Mapped[dict] = mapped_column(JSON)
    idempotency_key: Mapped[str] = mapped_column(
        String(128), unique=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
