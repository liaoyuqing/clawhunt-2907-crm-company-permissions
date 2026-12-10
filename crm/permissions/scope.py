"""Tenant (org) and site data scope for the CRM company object.

Two rules, both enforced at query level so that no handler can forget them:

1. every role sees only its own org_id; a record of another org is invisible;
2. every role except org_admin sees only companies whose site_id is inside the
   actor's site_ids. org_admin is org-wide (site_ids is not consulted).

The caller turns an invisible record into 404 (not 403) so the response cannot
be used to prove that a record exists outside the caller's scope.
"""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlalchemy import Select, false

from crm.iam.stub import Role, UserPrincipal

SCOPE_ATTRS = ("org_id", "site_id")


def _scoped_entity(query: Select) -> Any:
    descriptions = query.column_descriptions
    entity = descriptions[0].get("entity") if descriptions else None
    if entity is None:
        raise TypeError(
            "apply_company_scope() needs a query over an ORM entity that carries "
            "org_id and site_id"
        )
    missing = [attr for attr in SCOPE_ATTRS if not hasattr(entity, attr)]
    if missing:
        raise TypeError(f"{entity.__name__} lacks scope columns: {missing}")
    return entity


def apply_company_scope(query: Select, user: UserPrincipal) -> Select:
    """Restrict *query* to the rows *user* may see (org + site).

    Works for any mapped entity carrying org_id and site_id (Company,
    CompanyHistory), so list, detail, duplicate candidates and history share
    one predicate. Returns a new Select; the input is left untouched.
    """
    entity = _scoped_entity(query)
    scoped = query.where(getattr(entity, "org_id") == user.org_id)
    if user.role is Role.ORG_ADMIN:
        return scoped
    if not user.site_ids:
        # No site grant at all: match nothing rather than fall back to org-wide.
        return scoped.where(false())
    return scoped.where(getattr(entity, "site_id").in_(tuple(user.site_ids)))


def is_company_visible(company: Any, user: UserPrincipal) -> bool:
    """Python mirror of apply_company_scope(), for already-loaded rows."""
    if company is None or company.org_id != user.org_id:
        return False
    if user.role is Role.ORG_ADMIN:
        return True
    return company.site_id in user.site_ids


def not_found() -> HTTPException:
    """Single opaque 404 for every out-of-scope access."""
    return HTTPException(status_code=404, detail="company not found")


def assert_can_edit_owned(company: Any, user: UserPrincipal) -> None:
    """account_manager may only edit companies it owns; others read-only here.

    Called after the scope check, so an out-of-scope record is already a 404 and
    a 403 here never leaks existence outside the caller's org/site scope.
    """
    if user.role is Role.ACCOUNT_MANAGER and company.owner_user_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="account_manager may only modify companies it owns",
        )


def def_scope_note() -> str:  # pragma: no cover - documentation helper
    return "org_id equality plus site_id membership, applied in SQL"
