from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.core.config import Settings, get_settings
from app.db.session import check_database
from app.integrations.status import integration_status
from app.schemas.health import HealthResponse

router = APIRouter()


def get_database_ok() -> bool:
    return check_database()


def build_health(*, database_ok: bool, settings: Settings) -> HealthResponse:
    return HealthResponse(
        status="ok" if database_ok else "degraded",
        version=settings.app_version,
        environment=settings.app_env,
        database="ok" if database_ok else "unavailable",
        sandbox=settings.sandbox_mode,
        integrations=integration_status(settings),
    )


@router.get("/health", response_model=HealthResponse)
def health(
    database_ok: bool = Depends(get_database_ok),
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    body = build_health(database_ok=database_ok, settings=settings)
    status_code = 200 if body.status == "ok" else 503
    return JSONResponse(status_code=status_code, content=body.model_dump())
