"""Private supervisor API. The reviewer application never mounts these routes."""
from datetime import datetime, timedelta, timezone
import hmac
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import AuditLog, PendingAction, Product
from app.db.session import get_db
from app.services.business_reads import business_summary, product_row
from app.services.catalogue import matching_products

app = FastAPI(title="VyaparVoice private operations", docs_url=None, redoc_url=None, openapi_url=None)


def authenticate(authorization: Annotated[str, Header()] = "") -> None:
    settings = get_settings()
    token = settings.operations_token.get_secret_value()
    if len(token) < 32:
        raise HTTPException(503, "Operations access is not configured")
    if not hmac.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
        raise HTTPException(401, "Operations access required")


def read_only(_authorized: Annotated[None, Depends(authenticate)],
              db: Annotated[Session, Depends(get_db)]) -> Session:
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SET TRANSACTION READ ONLY"))
        db.execute(text("SET LOCAL statement_timeout = '4s'"))
    return db


ReadSession = Annotated[Session, Depends(read_only)]


@app.exception_handler(SQLAlchemyError)
async def unavailable(_request, _error):
    return JSONResponse({"status": "unavailable", "message": "Business records are temporarily unavailable."},
                        status_code=503)


@app.get("/inventory")
def inventory(db: ReadSession, product_name: Annotated[str, Query(max_length=150)] = ""):
    if product_name.strip():
        rows = matching_products(db, product_name)
    else:
        rows = db.scalars(select(Product).order_by(Product.name, Product.id).limit(31)).all()
    return {"products": [product_row(row) for row in rows[:30]], "truncated": len(rows) > 30}


@app.get("/low-stock")
def low_stock(db: ReadSession, threshold: Annotated[int, Query(ge=0, le=1000)] = 10):
    rows = db.scalars(select(Product).where(Product.stock <= threshold)
                      .order_by(Product.stock, Product.name, Product.id).limit(31)).all()
    return {"threshold_per_product_unit": threshold, "products": [product_row(row) for row in rows[:30]],
            "truncated": len(rows) > 30}


@app.get("/sales")
def sales(db: ReadSession):
    return business_summary(db)


@app.get("/audit")
def audit(db: ReadSession, days: Annotated[int, Query(ge=1, le=30)] = 7):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = db.execute(select(AuditLog.action, func.count(AuditLog.id)).where(AuditLog.created_at >= since)
                      .group_by(AuditLog.action).order_by(AuditLog.action))
    return {"days": days, "since_utc": since.isoformat(), "confirmed_actions": dict(rows.all())}


@app.get("/performance")
def performance(db: ReadSession):
    statuses = db.execute(select(PendingAction.status, func.count(PendingAction.id)).group_by(PendingAction.status))
    return {
        "shop_workflow_counts": dict(statuses.all()),
        "latency_source": "Phase 3 synthetic prototype evaluation (2026-12-05)",
        "speech_onset_to_server_activity_ms": 224.45, "speech_onset_to_interruption_event_ms": 257.74,
        "noise_speech_end_to_pcm_ms": 1994.18, "median_tool_ms": 17.955, "tool_samples": 6,
        "corrected_sale_speech_start_to_commit_ms": 19908.21, "p95_ms": None, "physical_barge_in_ms": None,
    }


@app.get("/economics")
def economics(_authorized: Annotated[None, Depends(authenticate)]):
    return {
        "source": "Phase 3 synthetic Gemini 3.8 Live evaluation (2026-12-05)",
        "sessions": 4, "successful_sales": 1, "estimated_inference_usd_per_successful_sale": "0.03294225",
        "projected_inference_usd": {"100": "3.29", "1000": "32.94", "10000": "329.42"},
        "scope": "Observed session mix. Excludes hosting, subscriptions, taxes and actual billing adjustments.",
    }
