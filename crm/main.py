"""FastAPI application factory.

create_app() wires the session factory, the (optional) schema bootstrap and the
routers. Tests inject an engine; deployments run `uvicorn crm.main:app` with
CRM_DATABASE_URL pointing at PostgreSQL 16.
"""

from __future__ import annotations

from fastapi import FastAPI

from crm.config import load_settings
from crm.db import build_engine, make_session_factory
from crm.models import Base
from crm.routers.companies import router as companies_router
from crm.routers.iam import router as iam_router

API_VERSION = "2026.12.09"


def create_app(
    *,
    engine=None,
    init_schema: bool = False,
    seed_demo: bool = False,
) -> FastAPI:
    settings = load_settings()
    engine = engine or build_engine(settings.database_url)
    app = FastAPI(
        title="CRM company permissions (fictional demo)",
        version=API_VERSION,
    )
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    if init_schema:
        Base.metadata.create_all(engine)
    if seed_demo:
        from crm.seed import seed_demo_data

        with app.state.session_factory() as session:
            seed_demo_data(session)
    app.include_router(companies_router, prefix="/api/crm")
    app.include_router(iam_router, prefix="/api/iam")
    return app


app = create_app(init_schema=True, seed_demo=load_settings().seed_demo)
