"""Route guard self-check for every /api/crm/ route.

Every /api/crm/ route must declare a permission dependency, i.e. one built by
crm.permissions.deps.require(). The check walks the app's route tree (both
directly registered APIRoutes and routers mounted with include_router, which
FastAPI >= 0.165 keeps as an _IncludedRouter node with its own prefix) and
fails with the list of offending routes, so a new CRM endpoint cannot ship
without an explicit permission gate.

Run as a module for the evidence log:

    python -m crm.permissions.guard                  # baseline, exit 0 when clean
    python -m crm.permissions.guard --inject-probe   # negative control, exit 1
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Iterable, Iterator, Sequence
from typing import NamedTuple

from fastapi import FastAPI
from fastapi.routing import APIRoute

from crm.db import build_engine
from crm.main import create_app
from crm.permissions.deps import PERMISSION_ATTR

CRM_PREFIX = "/api/crm/"


class RouteEntry(NamedTuple):
    """One effective route: full path, verbs, route object, inherited markers."""

    path: str
    methods: tuple[str, ...]
    route: APIRoute
    inherited_markers: tuple[str, ...]


def _depends_markers(depends: Iterable[object]) -> list[str]:
    markers: list[str] = []
    for item in depends:
        call = getattr(item, "dependency", item)
        marker = getattr(call, PERMISSION_ATTR, None)
        if marker:
            markers.append(marker)
    return markers


def _iter_entries(container: object, prefix: str, inherited: tuple[str, ...]) -> Iterator[RouteEntry]:
    for route in getattr(container, "routes", ()) or ():
        if isinstance(route, APIRoute):
            methods = tuple(sorted(getattr(route, "methods", None) or {"GET"}))
            yield RouteEntry(prefix + route.path, methods, route, inherited)
            continue
        original = getattr(route, "original_router", None)
        if original is None:
            continue
        context = getattr(route, "include_context", None)
        sub_prefix = prefix + (getattr(context, "prefix", "") or "")
        sub_inherited = inherited + tuple(
            _depends_markers(getattr(context, "dependencies", ()) or ())
        )
        yield from _iter_entries(original, sub_prefix, sub_inherited)


def iter_route_entries(app: FastAPI) -> list[RouteEntry]:
    return list(_iter_entries(app, "", ()))


def _dependant_markers(route: APIRoute) -> list[str]:
    dependant = getattr(route, "dependant", None)
    if dependant is None:
        return []
    found: list[str] = []
    stack = [dependant]
    while stack:
        node = stack.pop()
        marker = getattr(getattr(node, "call", None), PERMISSION_ATTR, None)
        if marker:
            found.append(marker)
        stack.extend(getattr(node, "dependencies", ()) or ())
    return found


def permission_markers(entry: RouteEntry) -> tuple[str, ...]:
    """Permission names declared for this route (own or inherited)."""
    found = list(entry.inherited_markers) + _dependant_markers(entry.route)
    return tuple(dict.fromkeys(found))


def route_label(entry: RouteEntry) -> str:
    return f"{','.join(entry.methods)} {entry.path}"


def crm_routes(app: FastAPI) -> list[RouteEntry]:
    return [entry for entry in iter_route_entries(app) if entry.path.startswith(CRM_PREFIX)]


def missing_permission_routes(app: FastAPI) -> list[str]:
    """Labels of /api/crm/ routes with no permission dependency, sorted."""
    return sorted(route_label(entry) for entry in crm_routes(app) if not permission_markers(entry))


def assert_all_crm_routes_guarded(app: FastAPI) -> None:
    """Raise AssertionError listing every unguarded /api/crm/ route."""
    routes = crm_routes(app)
    missing = missing_permission_routes(app)
    if missing:
        summary = [
            f"Route guard self-check failed: {len(missing)} of {len(routes)} "
            "/api/crm/ route(s) declare no permission dependency:",
        ]
        summary.extend(f"  - {label}" for label in missing)
        raise AssertionError("\n".join(summary))


def _probe_handler() -> dict[str, bool]:
    return {"ok": True}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CRM route permission-guard self-check")
    parser.add_argument(
        "--inject-probe",
        action="store_true",
        help="register one unguarded /api/crm/ route on purpose (negative control)",
    )
    args = parser.parse_args(argv)

    app = create_app(engine=build_engine("sqlite+pysqlite:///:memory:"))
    if args.inject_probe:
        app.add_api_route("/api/crm/_unguarded_probe", _probe_handler, methods=["GET"])
        print("probe injected: GET /api/crm/_unguarded_probe (no permission dependency)")

    routes = crm_routes(app)
    print(f"CRM routes inspected: {len(routes)}")
    for entry in routes:
        markers = ",".join(permission_markers(entry)) or "MISSING"
        print(f"  {route_label(entry)} -> permission={markers}")

    missing = missing_permission_routes(app)
    print(f"routes missing a permission dependency: {len(missing)}")
    for label in missing:
        print(f"  - {label}")
    if missing:
        print("RESULT: FAIL")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":  # pragma: no cover - exercised via subprocess test
    sys.exit(main())
