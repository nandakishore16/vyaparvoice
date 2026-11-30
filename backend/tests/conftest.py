from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api.health import get_database_ok
from app.core.config import get_settings
from app.main import app

PROVIDER_ENV = (
    "GEMINI_API_KEY",
    "SARVAM_API_KEY",
    "LANGFUSE_PUBLIC_KEY",
    "LANGFUSE_SECRET_KEY",
)


@pytest.fixture(autouse=True)
def keyless_environment(monkeypatch: pytest.MonkeyPatch):
    for name in PROVIDER_ENV:
        monkeypatch.setenv(name, "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def client():
    app.dependency_overrides[get_database_ok] = lambda: True
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
