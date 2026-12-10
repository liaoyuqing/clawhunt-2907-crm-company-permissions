"""AC2: cross-org and cross-site company reads return 404, never 403.

404 is deliberate: a 403 would confirm that the record exists outside the
caller's org or site scope, which is exactly what the data-scope rule forbids.
"""

from __future__ import annotations

import pytest

from crm.seed import DEMO_COMPANIES
from tests.support import (
    FOREIGN_ADMIN,
    actor_for_role,
    auth,
    company_ids,
    load_matrix,
)

MATRIX = load_matrix()
ROLES: list[str] = list(MATRIX["roles"])
IDS = company_ids()
NAME_BY_KEY = {row["key"]: row["name"] for row in DEMO_COMPANIES}


@pytest.mark.parametrize("role", ROLES)
def test_cross_org_detail_returns_404(client, role):
    """Every one of the seven roles gets 404 for an org-beta company."""
    actor_id = actor_for_role(role)
    response = client.get(f"/api/crm/companies/{IDS['B1']}", headers=auth(actor_id))
    assert response.status_code == 404, (role, response.status_code, response.text)
    assert response.json()["detail"] == "company not found"
    assert "示例企业庚" not in response.text


def test_service_role_is_scoped_like_everyone_else(client):
    """service is read-only on companies and obeys the same scope: in-scope 200,
    cross-org 404 (never 403, which would confirm the record exists)."""
    inside = client.get(f"/api/crm/companies/{IDS['A1']}", headers=auth("u-svc"))
    outside = client.get(f"/api/crm/companies/{IDS['B1']}", headers=auth("u-svc"))
    assert inside.status_code == 200
    assert outside.status_code == 404


def test_foreign_org_admin_cannot_read_company(client):
    response = client.get(f"/api/crm/companies/{IDS['A1']}", headers=auth(FOREIGN_ADMIN))
    assert response.status_code == 404


@pytest.mark.parametrize(
    "actor_id,company_key",
    [
        ("u-view", "A3"),
        ("u-am1", "A3"),
        ("u-sales", "A3"),
        ("u-svc", "A3"),
        ("u-fin", "A1"),
        ("u-fin", "A2"),
    ],
)
def test_cross_site_detail_returns_404(client, actor_id, company_key):
    response = client.get(f"/api/crm/companies/{IDS[company_key]}", headers=auth(actor_id))
    assert response.status_code == 404, (actor_id, company_key, response.status_code)


def test_cross_site_is_404_where_org_admin_gets_200(client):
    """Same record, same role class: out-of-site 404 vs org-wide 200."""
    denied = client.get(f"/api/crm/companies/{IDS['A3']}", headers=auth("u-view"))
    allowed = client.get(f"/api/crm/companies/{IDS['A3']}", headers=auth("u-admin"))
    assert denied.status_code == 404
    assert allowed.status_code == 200


def test_org_admin_is_not_restricted_by_site(client):
    for key in ("A1", "A2", "A3", "A4"):
        response = client.get(f"/api/crm/companies/{IDS[key]}", headers=auth("u-admin"))
        assert response.status_code == 200, (key, response.status_code)


def test_ops_manager_with_both_sites_sees_both(client):
    for key in ("A1", "A3"):
        response = client.get(f"/api/crm/companies/{IDS[key]}", headers=auth("u-ops"))
        assert response.status_code == 200, (key, response.status_code)


@pytest.mark.parametrize(
    "actor_id,expected_keys",
    [
        ("u-admin", {"A1", "A2", "A3", "A4"}),
        ("u-ops", {"A1", "A2", "A3", "A4"}),
        ("u-am1", {"A1", "A2"}),
        ("u-sales", {"A1", "A2"}),
        ("u-view", {"A1", "A2"}),
        ("u-fin", {"A3", "A4"}),
        ("u-svc", {"A1", "A2"}),
    ],
)
def test_list_returns_only_rows_in_scope(client, actor_id, expected_keys):
    response = client.get("/api/crm/companies", headers=auth(actor_id))
    assert response.status_code == 200
    returned = {item["id"] for item in response.json()}
    expected = {IDS[key] for key in expected_keys}
    assert returned == expected


def test_list_excludes_soft_deleted_rows(client):
    response = client.get("/api/crm/companies", headers=auth("u-admin"))
    names = {item["name"] for item in response.json()}
    assert all("已删除" not in name for name in names)


def test_list_excludes_other_org_rows(client):
    response = client.get("/api/crm/companies", headers=auth("u-admin"))
    orgs = {item["org_id"] for item in response.json()}
    assert orgs == {"org-alpha"}


def test_dedup_candidates_are_scoped(client):
    admin = client.get(
        "/api/crm/companies/dedup-candidates",
        params={"name": "示例企业"},
        headers=auth("u-admin"),
    )
    viewer = client.get(
        "/api/crm/companies/dedup-candidates",
        params={"name": "示例企业"},
        headers=auth("u-view"),
    )
    finance = client.get(
        "/api/crm/companies/dedup-candidates",
        params={"name": "示例企业"},
        headers=auth("u-fin"),
    )
    assert admin.status_code == viewer.status_code == finance.status_code == 200
    assert {item["site_id"] for item in viewer.json()} == {"site-north"}
    assert {item["site_id"] for item in finance.json()} == {"site-south"}
    assert len(admin.json()) == 4
    assert len(viewer.json()) == 2
    assert len(finance.json()) == 2


def test_dedup_candidates_never_leak_other_org(client):
    response = client.get(
        "/api/crm/companies/dedup-candidates",
        params={"name": "示例企业"},
        headers=auth("u-admin"),
    )
    assert {item["org_id"] for item in response.json()} == {"org-alpha"}


def test_history_cross_org_returns_404(client):
    response = client.get(f"/api/crm/companies/{IDS['B1']}/history", headers=auth("u-admin"))
    assert response.status_code == 404


def test_history_in_scope_returns_rows(client):
    response = client.get(f"/api/crm/companies/{IDS['A1']}/history", headers=auth("u-view"))
    assert response.status_code == 200
    assert response.json()
    assert all(item["company_id"] == IDS["A1"] for item in response.json())


def test_unknown_company_id_returns_404(client):
    response = client.get(
        "/api/crm/companies/00000000-0000-0000-0000-000000000000",
        headers=auth("u-admin"),
    )
    assert response.status_code == 404


def test_missing_actor_header_is_401_not_404(client):
    response = client.get(f"/api/crm/companies/{IDS['A1']}")
    assert response.status_code == 401


def test_scope_filters_compile_for_postgresql():
    """The predicate is plain SQL, so it compiles for PostgreSQL too."""
    from sqlalchemy import select
    from sqlalchemy.dialects import postgresql

    from crm.iam.stub import STUB_USERS
    from crm.models import Company
    from crm.permissions.scope import apply_company_scope

    query = apply_company_scope(select(Company), STUB_USERS["u-view"])
    sql = str(
        query.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "FROM crm_company" in sql
    assert "org_id = 'org-alpha'" in sql
    assert "site_id IN ('site-north')" in sql
    where_clause = sql.split("WHERE", 1)[1]
    assert "deleted_at" not in where_clause  # soft-delete filter stays in the handler


def test_apply_company_scope_rejects_unscoped_entity():
    import pytest as _pytest
    from sqlalchemy import select

    from crm.iam.stub import STUB_USERS
    from crm.models import CompanyHistory
    from crm.permissions.scope import apply_company_scope

    # CompanyHistory carries org_id/site_id, so it is accepted ...
    apply_company_scope(select(CompanyHistory), STUB_USERS["u-view"])
    # ... while a query without an ORM entity is rejected loudly.
    with _pytest.raises(TypeError):
        apply_company_scope(select(1), STUB_USERS["u-view"])
