"""Shared helpers: YAML matrix loading, actors, request building."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

import yaml

from crm.iam.stub import Role, STUB_USERS
from crm.seed import DEMO_COMPANIES, demo_id

REPO_ROOT = Path(__file__).resolve().parents[1]
MATRIX_PATH = REPO_ROOT / "crm" / "permissions" / "matrix" / "company.yaml"

ROLE_ACTORS: dict[str, str] = {
    "org_admin": "u-admin",
    "ops_manager": "u-ops",
    "account_manager": "u-am1",
    "sales": "u-sales",
    "finance": "u-fin",
    "viewer": "u-view",
    "service": "u-svc",
}

FOREIGN_ADMIN = "u-admin-b"


def load_matrix(path: Path = MATRIX_PATH) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def actor_for_role(role: str) -> str:
    try:
        return ROLE_ACTORS[role]
    except KeyError as exc:  # pragma: no cover - matrix typo guard
        raise AssertionError(f"no stub actor mapped for role {role!r}") from exc


def auth(actor_id: str) -> dict[str, str]:
    return {"X-Stub-User": actor_id}


def company_ids() -> dict[str, str]:
    return {row["key"]: str(demo_id(row["key"])) for row in DEMO_COMPANIES}


def live_rows(actor_id: str) -> list[dict]:
    """Non-deleted seed rows inside the actor's org and site scope."""
    actor = STUB_USERS[actor_id]
    rows = [row for row in DEMO_COMPANIES if row["org_id"] == actor.org_id and not row["deleted"]]
    if actor.role is not Role.ORG_ADMIN:
        rows = [row for row in rows if row["site_id"] in actor.site_ids]
    assert rows, f"seed has no live company visible to {actor_id}"
    return rows


def deleted_rows(actor_id: str) -> list[dict]:
    actor = STUB_USERS[actor_id]
    rows = [row for row in DEMO_COMPANIES if row["org_id"] == actor.org_id and row["deleted"]]
    if actor.role is not Role.ORG_ADMIN:
        rows = [row for row in rows if row["site_id"] in actor.site_ids]
    assert rows, f"seed has no deleted company visible to {actor_id}"
    return rows


def resolve_targets(actor_id: str) -> dict[str, str]:
    actor = STUB_USERS[actor_id]
    live = live_rows(actor_id)
    owned = [row for row in live if row["owner_user_id"] == actor_id]
    primary = (owned or live)[0]
    other = next(row for row in live if row["key"] != primary["key"])
    deleted = deleted_rows(actor_id)[0]
    return {
        "target_id": str(demo_id(primary["key"])),
        "other_id": str(demo_id(other["key"])),
        "deleted_id": str(demo_id(deleted["key"])),
        "target_key": primary["key"],
        "other_key": other["key"],
        "deleted_key": deleted["key"],
        "actor_id": actor_id,
        "actor_site": actor.site_ids[0] if actor.site_ids else "site-north",
    }


def _substitute(value: Any, values: dict[str, str]) -> Any:
    if isinstance(value, str):
        rendered = value
        for key, replacement in values.items():
            rendered = rendered.replace("{" + key + "}", replacement)
        return rendered
    if isinstance(value, dict):
        return {key: _substitute(item, values) for key, item in value.items()}
    if isinstance(value, list):
        return [_substitute(item, values) for item in value]
    return value


def build_request(spec: dict, actor_id: str) -> tuple[str, str, Any]:
    values = resolve_targets(actor_id)
    method = spec["method"].upper()
    path = _substitute(spec["path"], values)
    body = _substitute(spec.get("body"), values)
    return method, path, body


def as_uuid(value: str) -> uuid.UUID:
    return uuid.UUID(str(value))
