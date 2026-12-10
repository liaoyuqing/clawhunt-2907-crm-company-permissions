"""Fixtures: one isolated in-memory database per test, seeded with fictional rows."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from crm.db import make_session_factory
from crm.main import create_app
from crm.models import Base
from crm.seed import seed_demo_data


@pytest.fixture()
def engine():
    eng = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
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
