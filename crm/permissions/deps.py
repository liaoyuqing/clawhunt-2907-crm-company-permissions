"""Role policy and the permission dependency every CRM route must declare.

A route declares a permission by depending on require("<permission>"). The
returned dependency carries the permission name as an attribute, which is what
the route guard in crm/permissions/guard.py looks for; a route that omits it
fails the guard self-check.
"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, HTTPException

from crm.iam.stub import Role, UserPrincipal, get_current_user

PERMISSION_ATTR = "__crm_permission__"

# service is read-only on companies plus its health-score writeback: it must be
# able to locate the company it scores, and every role is subject to the same
# org/site data scope (cross-org and cross-site reads are 404 for all of them).
READ_ROLES = frozenset({
    Role.ORG_ADMIN,
    Role.OPS_MANAGER,
    Role.ACCOUNT_MANAGER,
    Role.SALES,
    Role.FINANCE,
    Role.VIEWER,
    Role.SERVICE,
})
WRITE_ROLES = frozenset({Role.ORG_ADMIN, Role.OPS_MANAGER, Role.ACCOUNT_MANAGER})
MANAGE_ROLES = frozenset({Role.ORG_ADMIN, Role.OPS_MANAGER})
SERVICE_ONLY = frozenset({Role.SERVICE})

POLICY: dict[str, frozenset[Role]] = {
    "company:list": READ_ROLES,
    "company:read": READ_ROLES,
    "company:create": WRITE_ROLES,
    "company:update": WRITE_ROLES,
    "company:delete": MANAGE_ROLES,
    "company:restore": MANAGE_ROLES,
    "company:lifecycle": WRITE_ROLES,
    "company:health_score": SERVICE_ONLY,
    "company:dedup": READ_ROLES,
    "company:merge": MANAGE_ROLES,
    "company:history": READ_ROLES,
}


def is_permitted(permission: str, user: UserPrincipal) -> bool:
    allowed = POLICY.get(permission)
    if allowed is None:
        raise KeyError(f"unknown permission: {permission}")
    return user.role in allowed


def require(permission: str) -> Callable[..., UserPrincipal]:
    """Build the dependency that gates a route on *permission*."""
    if permission not in POLICY:
        raise KeyError(f"unknown permission: {permission}")

    def dependency(user: UserPrincipal = Depends(get_current_user)) -> UserPrincipal:
        if not is_permitted(permission, user):
            raise HTTPException(
                status_code=403,
                detail=f"role {user.role.value} may not perform {permission}",
            )
        return user

    setattr(dependency, PERMISSION_ATTR, permission)
    dependency.__name__ = f"require_{permission.replace(':', '_')}"
    return dependency
