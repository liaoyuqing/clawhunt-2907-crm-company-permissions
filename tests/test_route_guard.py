"""AC3: the route guard fails when an unguarded /api/crm/ route is registered.

The guard walks the real app (11 CRM routes, all carrying a permission
dependency) and fails with the route list when one is added without a
dependency, which is what keeps new endpoints from shipping ungated.
"""

from __future__ import annotations

import os
import subprocess
import sys

import pytest
from fastapi import Depends

from crm.iam.stub import get_current_user
from crm.main import create_app
from crm.permissions.deps import require
from crm.permissions.guard import (
    assert_all_crm_routes_guarded,
    crm_routes,
    iter_route_entries,
    missing_permission_routes,
    permission_markers,
)
from tests.support import REPO_ROOT

PROBE_PATH = "/api/crm/_unguarded_probe"


def _probe_handler() -> dict[str, bool]:
    return {"ok": True}


def _guarded_probe_handler() -> dict[str, bool]:
    return {"ok": True}


def test_live_app_has_no_unguarded_crm_routes(app):
    assert missing_permission_routes(app) == []
    assert_all_crm_routes_guarded(app)  # must not raise


def test_live_app_exposes_eleven_crm_routes(app):
    routes = crm_routes(app)
    assert len(routes) == 11
    assert len(iter_route_entries(app)) >= len(routes)
    for entry in routes:
        assert permission_markers(entry), entry.path


def test_guard_fails_when_unguarded_route_injected(engine):
    """The negative control required by AC3."""
    app = create_app(engine=engine)
    app.add_api_route(PROBE_PATH, _probe_handler, methods=["GET"])

    missing = missing_permission_routes(app)
    assert missing == [f"GET {PROBE_PATH}"]

    with pytest.raises(AssertionError) as excinfo:
        assert_all_crm_routes_guarded(app)
    message = str(excinfo.value)
    assert f"GET {PROBE_PATH}" in message
    assert "1 of 12" in message


def test_guard_accepts_route_with_permission_dependency(engine):
    app = create_app(engine=engine)
    app.add_api_route(
        PROBE_PATH,
        _guarded_probe_handler,
        methods=["GET"],
        dependencies=[Depends(require("company:list"))],
    )
    assert missing_permission_routes(app) == []
    assert_all_crm_routes_guarded(app)


def test_guard_flags_authentication_only_route(engine):
    """A 401 gate is not a permission gate: the guard must still fail."""
    app = create_app(engine=engine)
    app.add_api_route(
        PROBE_PATH,
        _guarded_probe_handler,
        methods=["GET"],
        dependencies=[Depends(get_current_user)],
    )
    assert missing_permission_routes(app) == [f"GET {PROBE_PATH}"]


def test_guard_ignores_non_crm_routes(engine):
    app = create_app(engine=engine)
    app.add_api_route("/api/iam/_probe", _probe_handler, methods=["GET"])
    assert missing_permission_routes(app) == []


def test_guard_reports_route_list_when_several_are_missing(engine):
    app = create_app(engine=engine)
    app.add_api_route(PROBE_PATH, _probe_handler, methods=["GET"])
    app.add_api_route(PROBE_PATH + "_two", _probe_handler, methods=["POST"])
    missing = missing_permission_routes(app)
    assert missing == [f"GET {PROBE_PATH}", f"POST {PROBE_PATH}_two"]


def _run_guard(*args: str) -> subprocess.CompletedProcess[str]:
    env = {
        **os.environ,
        "PYTHONPATH": str(REPO_ROOT),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    return subprocess.run(
        [sys.executable, "-m", "crm.permissions.guard", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=180,
        env=env,
    )


def test_guard_cli_baseline_exit_zero():
    result = _run_guard()
    assert result.returncode == 0, result.stderr
    assert "CRM routes inspected: 11" in result.stdout
    assert "routes missing a permission dependency: 0" in result.stdout
    assert "RESULT: PASS" in result.stdout


def test_guard_cli_negative_control_exit_one():
    result = _run_guard("--inject-probe")
    assert result.returncode == 1
    assert "probe injected" in result.stdout
    assert f"GET {PROBE_PATH}" in result.stdout
    assert "routes missing a permission dependency: 1" in result.stdout
    assert "RESULT: FAIL" in result.stdout
