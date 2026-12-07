from __future__ import annotations

import logging
from collections.abc import Iterator
from contextvars import ContextVar
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None
reviewer_database: ContextVar[str | None] = ContextVar("reviewer_database", default=None)


@lru_cache(maxsize=16)
def reviewer_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True, pool_size=3, max_overflow=0, pool_timeout=4)


def get_engine() -> Engine:
    global _engine, _session_factory
    if _engine is None:
        _engine = create_engine(get_settings().database_url, pool_pre_ping=True)
        _session_factory = sessionmaker(bind=_engine, autoflush=False, autocommit=False)
    return _engine


def get_db() -> Iterator[Session]:
    database = reviewer_database.get()
    if database is not None:
        with Session(reviewer_engine(database), autoflush=False) as session:
            yield session
        return
    factory = _session_factory if _session_factory is not None else None
    if factory is None:
        get_engine()
        factory = _session_factory
    if factory is None:
        raise RuntimeError("Database session factory was not created")
    session = factory()
    try:
        yield session
    finally:
        session.close()


def check_database() -> bool:
    try:
        database = reviewer_database.get()
        engine = reviewer_engine(database) if database is not None else get_engine()
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        logger.warning("database check failed")
        return False
