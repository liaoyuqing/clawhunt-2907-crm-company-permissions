"""IAM stub surface (not under /api/crm/, so the CRM guard does not cover it)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from crm.iam.stub import UserPrincipal, get_current_user
from crm.schemas import PrincipalOut

router = APIRouter(tags=["iam"])


@router.get("/me", response_model=PrincipalOut)
def read_me(user: UserPrincipal = Depends(get_current_user)) -> PrincipalOut:
    return PrincipalOut(
        id=user.id,
        org_id=user.org_id,
        role=user.role.value,
        site_ids=list(user.site_ids),
    )
