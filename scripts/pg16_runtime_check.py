"""PostgreSQL 16 runtime checks for the two SQLite/PostgreSQL semantic gaps.

Run against the same database as the pytest suite::

    set CLAWHUNT_TEST_DATABASE_URL=postgresql+psycopg://<user>:<password>@<host>:5432/<db>
    python scripts/pg16_runtime_check.py

It prints the server version and database actually reached, verifies that
crm_company.id is a native UUID primary key, shows that Company.name.ilike()
compiles to a real ILIKE on PostgreSQL, and exercises the HTTP dedup endpoint
with an ASCII mixed-case name asked in lower case. Exit code 0 means all
checks passed; the probe row is removed again at the end.
"""

from __future__ import annotations

import importlib.metadata
import os
import sys
import uuid

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.dialects import postgresql

from crm.db import make_session_factory
from crm.main import create_app
from crm.models import Base, Company
from crm.seed import seed_demo_data

DATABASE_URL_ENV_VARS = ("CLAWHUNT_TEST_DATABASE_URL", "TEST_DATABASE_URL")


def _database_url() -> str:
    for name in DATABASE_URL_ENV_VARS:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    raise SystemExit("set CLAWHUNT_TEST_DATABASE_URL (or TEST_DATABASE_URL) first")


def main() -> int:
    url = _database_url()
    if not url.startswith("postgresql"):
        print("NOT A POSTGRESQL URL; this check is only meaningful on PostgreSQL")
        return 2
    print("driver: psycopg " + importlib.metadata.version("psycopg"))
    print("target: database configured through CLAWHUNT_TEST_DATABASE_URL (credentials not printed)")

    engine = create_engine(url, future=True, pool_pre_ping=True)
    Base.metadata.create_all(engine)  # no Alembic in this ticket
    factory = make_session_factory(engine)
    with factory() as session:
        seed_demo_data(session)

    ok = True
    with engine.connect() as connection:
        version = connection.execute(text("select version()")).scalar_one()
        database = connection.execute(text("select current_database()")).scalar_one()
        collate = connection.execute(
            text("select datcollate from pg_database where datname = current_database()")
        ).scalar_one()
        print(f"server: {version}")
        print(f"database: {database} (datcollate={collate})")

        data_type, udt_name = connection.execute(
            text(
                "select data_type, udt_name from information_schema.columns "
                "where table_name = 'crm_company' and column_name = 'id'"
            )
        ).one()
        pk = connection.execute(
            text(
                "select constraint_type from information_schema.table_constraints "
                "where table_name = 'crm_company' and constraint_type = 'PRIMARY KEY'"
            )
        ).scalar_one_or_none()
        print(f"crm_company.id column: data_type={data_type} udt_name={udt_name}")
        print(f"crm_company primary key: {pk}")
        ok = ok and data_type == "uuid" and udt_name == "uuid" and pk == "PRIMARY KEY"

        probe = connection.execute(text("select 'Acme Fictional Ltd' ilike '%acme%'")).scalar_one()
        print(f"server ILIKE probe (ASCII case): {probe}")
        ok = ok and probe is True

    predicate = select(Company).where(Company.name.ilike("%acme%")).whereclause
    compiled = str(predicate.compile(dialect=postgresql.dialect()))
    print(f"compiled dedup predicate: {compiled} (pattern: %acme%)")
    ok = ok and "ILIKE" in compiled.upper()

    created_id = None
    app = create_app(engine=engine)
    with TestClient(app) as client:
        created = client.post(
            "/api/crm/companies",
            json={
                "name": "Acme Fictional Ltd",
                "owner_user_id": "u-am1",
                "site_id": "site-north",
            },
            headers={"X-Stub-User": "u-am1"},
        )
        print(f"POST /api/crm/companies -> {created.status_code}")
        ok = ok and created.status_code == 201
        if created.status_code == 201:
            created_id = uuid.UUID(created.json()["id"])

        found = client.get(
            "/api/crm/companies/dedup-candidates",
            params={"name": "acme"},
            headers={"X-Stub-User": "u-am1"},
        )
        names = [item["name"] for item in found.json()] if found.status_code == 200 else []
        print(f"GET dedup-candidates?name=acme -> {found.status_code}, matches={names}")
        ok = ok and found.status_code == 200 and "Acme Fictional Ltd" in names

    if created_id is not None:
        with engine.begin() as connection:
            connection.execute(
                text("delete from crm_company_history where company_id = :cid"),
                {"cid": created_id},
            )
            connection.execute(
                text("delete from crm_company where id = :cid"),
                {"cid": created_id},
            )
        print("cleanup: probe company row removed")

    engine.dispose()
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
