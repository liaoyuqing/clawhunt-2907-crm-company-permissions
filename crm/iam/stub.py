"""IAM stub used until S2-IAM (identity, roles, data scope) lands.

Every real user carries org_id and the site_ids they may touch. The HTTP
surface below accepts an actor id in the X-Stub-User header and resolves it
against a fixed in-memory directory; production swaps get_current_user for the
S2-IAM token exchange and keeps the same UserPrincipal shape.

All users and identifiers are fictional.
"""

from __future__ import annotations

from enum import Enum
from typing import Annotated

from fastapi import Header, HTTPException
from pydantic import BaseModel, Field


class Role(str, Enum):
    ORG_ADMIN = "org_admin"
    OPS_MANAGER = "ops_manager"
    ACCOUNT_MANAGER = "account_manager"
    SALES = "sales"
    FINANCE = "finance"
    VIEWER = "viewer"
    SERVICE = "service"

    def __str__(self) -> str:  # keeps pytest ids readable
        return self.value


class UserPrincipal(BaseModel):
    """Authenticated actor plus the org/site scope it may see."""

    id: str
    org_id: str
    role: Role
    site_ids: tuple[str, ...] = Field(default_factory=tuple)
    display_name: str = ""


STUB_USERS: dict[str, UserPrincipal] = {
    "u-admin": UserPrincipal(
        id="u-admin", org_id="org-alpha", role=Role.ORG_ADMIN, display_name="平台管理员（虚构）"
    ),
    "u-ops": UserPrincipal(
        id="u-ops",
        org_id="org-alpha",
        role=Role.OPS_MANAGER,
        site_ids=("site-north", "site-south"),
        display_name="运营经理（虚构）",
    ),
    "u-am1": UserPrincipal(
        id="u-am1",
        org_id="org-alpha",
        role=Role.ACCOUNT_MANAGER,
        site_ids=("site-north",),
        display_name="客户经理甲（虚构）",
    ),
    "u-am2": UserPrincipal(
        id="u-am2",
        org_id="org-alpha",
        role=Role.ACCOUNT_MANAGER,
        site_ids=("site-north",),
        display_name="客户经理乙（虚构）",
    ),
    "u-am3": UserPrincipal(
        id="u-am3",
        org_id="org-alpha",
        role=Role.ACCOUNT_MANAGER,
        site_ids=("site-south",),
        display_name="客户经理丙（虚构）",
    ),
    "u-am4": UserPrincipal(
        id="u-am4",
        org_id="org-alpha",
        role=Role.ACCOUNT_MANAGER,
        site_ids=("site-south",),
        display_name="客户经理丁（虚构）",
    ),
    "u-sales": UserPrincipal(
        id="u-sales",
        org_id="org-alpha",
        role=Role.SALES,
        site_ids=("site-north",),
        display_name="招商业务员（虚构）",
    ),
    "u-fin": UserPrincipal(
        id="u-fin",
        org_id="org-alpha",
        role=Role.FINANCE,
        site_ids=("site-south",),
        display_name="财务（虚构）",
    ),
    "u-view": UserPrincipal(
        id="u-view",
        org_id="org-alpha",
        role=Role.VIEWER,
        site_ids=("site-north",),
        display_name="只读账号（虚构）",
    ),
    "u-svc": UserPrincipal(
        id="u-svc",
        org_id="org-alpha",
        role=Role.SERVICE,
        site_ids=("site-north",),
        display_name="服务调用方（虚构）",
    ),
    "u-admin-b": UserPrincipal(
        id="u-admin-b", org_id="org-beta", role=Role.ORG_ADMIN, display_name="另一 org 管理员（虚构）"
    ),
    "u-am-b1": UserPrincipal(
        id="u-am-b1",
        org_id="org-beta",
        role=Role.ACCOUNT_MANAGER,
        site_ids=("site-east",),
        display_name="另一 org 客户经理（虚构）",
    ),
}


def get_current_user(
    x_stub_user: Annotated[str | None, Header(alias="X-Stub-User")] = None,
) -> UserPrincipal:
    """Resolve the caller. Missing or unknown actor -> 401, never 403."""
    if not x_stub_user:
        raise HTTPException(status_code=401, detail="missing actor header")
    user = STUB_USERS.get(x_stub_user)
    if user is None:
        raise HTTPException(status_code=401, detail="unknown actor")
    return user
