"""Engine and session wiring.

The test suite defaults to an in-memory SQLite database so it runs with no
external service; setting CLAWHUNT_TEST_DATABASE_URL (or TEST_DATABASE_URL)
runs the same cases against PostgreSQL 16 instead. Production deployments point
CRM_DATABASE_URL at PostgreSQL 16 (postgresql+psycopg://...); the schema and the
scope predicates are portable.
"""

from __future__ import annotations

from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from crm.config import load_settings


def build_engine(database_url: str | None = None) -> Engine:
    url = database_url or load_settings().database_url
    kwargs: dict = {"future": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if ":memory:" in url:
            # One shared connection, otherwise every session sees an empty database.
            kwargs["poolclass"] = StaticPool
    return create_engine(url, **kwargs)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def get_db(request: Request) -> Iterator[Session]:
    """FastAPI dependency: one session per request, closed afterwards."""
    factory = request.app.state.session_factory
    session = factory()
    try:
        yield session
    finally:
        session.close()
