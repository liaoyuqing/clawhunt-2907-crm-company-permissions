"""AC1: every role x endpoint combination in company.yaml has a case and passes.

The cases are generated from crm/permissions/matrix/company.yaml, so the YAML
is the single source of truth: adding an endpoint or a role without updating
the matrix fails test_matrix_covers_all_role_endpoint_combinations, and adding
a route without a matrix row fails test_matrix_covers_every_company_route.
"""

from __future__ import annotations

import pytest

from crm.permissions.guard import crm_routes
from tests.support import (
    actor_for_role,
    auth,
    build_request,
    load_matrix,
)

MATRIX = load_matrix()
ROLES: list[str] = list(MATRIX["roles"])
ENDPOINTS: dict = MATRIX["endpoints"]
CASES = [(key, role) for key in ENDPOINTS for role in ROLES]
CASE_IDS = [f"{key}-{role}" for key, role in CASES]
EXPECTED_CODES = {200, 201, 204, 403}


def test_matrix_declares_all_seven_roles():
    assert ROLES == [
        "org_admin",
        "ops_manager",
        "account_manager",
        "sales",
        "finance",
        "viewer",
        "service",
    ]


def test_matrix_covers_all_role_endpoint_combinations():
    assert len(ENDPOINTS) == 11, sorted(ENDPOINTS)
    assert len(CASES) == len(ROLES) * len(ENDPOINTS) == 77
    for key, spec in ENDPOINTS.items():
        assert set(spec["expected"]) == set(ROLES), f"{key} misses roles"


def test_matrix_expected_codes_are_http_statuses_or_forbidden():
    for key, spec in ENDPOINTS.items():
        for role, code in spec["expected"].items():
            assert code in EXPECTED_CODES, f"{key}/{role}: {code}"


def test_matrix_covers_every_company_route(app):
    """Every registered /api/crm/ route has exactly one matrix row."""
    registered = {(entry.methods[0], entry.path) for entry in crm_routes(app)}
    declared = set()
    for spec in ENDPOINTS.values():
        path = spec["path"].split("?", 1)[0]
        path = path.replace("{target_id}", "{company_id}").replace(
            "{deleted_id}", "{company_id}"
        )
        declared.add((spec["method"], path))
    assert declared == registered
    assert len(declared) == 11


@pytest.mark.parametrize("endpoint_key,role", CASES, ids=CASE_IDS)
def test_matrix_case(client, endpoint_key, role):
    spec = ENDPOINTS[endpoint_key]
    actor_id = actor_for_role(role)
    method, path, body = build_request(spec, actor_id)
    expected = spec["expected"][role]
    response = client.request(method, path, json=body, headers=auth(actor_id))
    assert response.status_code == expected, (
        f"{role} -> {method} {path}: expected {expected}, got "
        f"{response.status_code} ({response.text})"
    )
