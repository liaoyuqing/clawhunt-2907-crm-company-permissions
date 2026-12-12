"""Fixtures: one isolated database per test, seeded with fictional rows.

Default: every test gets a private in-memory SQLite database, so the suite
runs with no external service. Point ``CLAWHUNT_TEST_DATABASE_URL`` (or
``TEST_DATABASE_URL``) at a PostgreSQL server to run the exact same cases
against the target database, for example::

    postgresql+psycopg://<user>:<password>@<host>:5432/<database>

Server mode bootstraps the schema once with ``Base.metadata.create_all`` (this
ticket ships no Alembic migrations) and then, before each test, truncates the
CRM tables and re-inserts the deterministic seed. Tables are never dropped or
recreated, so a shared database is safe to reuse between runs.
"""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool

from crm.db import make_session_factory
from crm.main import create_app
from crm.models import Base
from crm.seed import seed_demo_data

DATABASE_URL_ENV_VARS = ("CLAWHUNT_TEST_DATABASE_URL", "TEST_DATABASE_URL")
SQLITE_MEMORY_URL = "sqlite+pysqlite:///:memory:"


def _configured_database_url() -> str:
    """The external test database, or an empty string for the SQLite default."""
    for name in DATABASE_URL_ENV_VARS:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return ""


def _make_engine(url: str) -> Engine:
    kwargs: dict = {"future": True}
    if url.startswith("sqlite"):
        if ":memory:" in url:
            kwargs["connect_args"] = {"check_same_thread": False}
            kwargs["poolclass"] = StaticPool
    else:
        kwargs["pool_pre_ping"] = True
    return create_engine(url, **kwargs)


def _reset_tables(engine: Engine) -> None:
    """Empty every table without dropping it (server-safe between cases)."""
    tables = list(Base.metadata.sorted_tables)
    with engine.begin() as connection:
        if engine.dialect.name == "postgresql":
            names = ", ".join(f'"{table.name}"' for table in tables)
            connection.execute(text(f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"))
        else:
            # One statement per table, children first (portable to SQLite files).
            for table in reversed(tables):
                connection.execute(text(f'DELETE FROM "{table.name}"'))


@pytest.fixture(scope="session")
def shared_engine() -> Engine | None:
    """Session-wide engine for an externally configured database (e.g. PG 16)."""
    url = _configured_database_url()
    if not url:
        yield None
        return
    engine = _make_engine(url)
    # No Alembic in this ticket: test-only bootstrap, create-if-missing only.
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def engine(shared_engine):
    if shared_engine is not None:
        _reset_tables(shared_engine)
        factory = make_session_factory(shared_engine)
        with factory() as session:
            seed_demo_data(session, force=True)
        yield shared_engine
        return

    eng = _make_engine(SQLITE_MEMORY_URL)
    Base.metadata.create_all(eng)
    factory = make_session_factory(eng)
    with factory() as session:
        seed_demo_data(session, force=True)
    yield eng
    eng.dispose()


@pytest.fixture()
def app(engine):
    return create_app(engine=engine)


@pytest.fixture()
def client(app):
    with TestClient(app) as test_client:
        yield test_client
