"""Company endpoints, each gated by an explicit permission dependency.

Read/write handlers run through apply_company_scope() first; an out-of-scope
record is reported as 404. Ownership (account_manager) is checked only after the
scope check, so 403 never reveals a record outside the caller's org/site scope.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from crm.db import get_db
from crm.iam.stub import Role, UserPrincipal
from crm.models import Company, CompanyHistory, utcnow
from crm.permissions.deps import require
from crm.permissions.scope import (
    apply_company_scope,
    assert_can_edit_owned,
    not_found,
)
from crm.schemas import (
    CompanyCreate,
    CompanyHealthScore,
    CompanyHistoryOut,
    CompanyLifecycle,
    CompanyMerge,
    CompanyOut,
    CompanyUpdate,
)

router = APIRouter(tags=["crm-companies"])

MAX_PAGE_SIZE = 200


def _record(
    db: Session,
    user: UserPrincipal,
    company: Company,
    action: str,
    note: str = "",
) -> None:
    db.add(
        CompanyHistory(
            org_id=company.org_id,
            site_id=company.site_id,
            company_id=company.id,
            action=action,
            actor_user_id=user.id,
            note=note,
            created_at=utcnow(),
        )
    )


def _load_company(
    db: Session,
    user: UserPrincipal,
    company_id: uuid.UUID,
    *,
    expect_deleted: bool = False,
) -> Company:
    stmt = apply_company_scope(select(Company).where(Company.id == company_id), user)
    company = db.execute(stmt).scalar_one_or_none()
    if company is None:
        raise not_found()
    if expect_deleted and company.deleted_at is None:
        raise not_found()
    if not expect_deleted and company.deleted_at is not None:
        raise not_found()
    return company


@router.get("/companies", response_model=list[CompanyOut])
def list_companies(
    user: UserPrincipal = Depends(require("company:list")),
    db: Session = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0),
) -> list[Company]:
    stmt = select(Company).where(Company.deleted_at.is_(None))
    stmt = apply_company_scope(stmt, user).order_by(Company.name).limit(limit).offset(offset)
    return list(db.execute(stmt).scalars())


@router.post("/companies", response_model=CompanyOut, status_code=201)
def create_company(
    payload: CompanyCreate,
    user: UserPrincipal = Depends(require("company:create")),
    db: Session = Depends(get_db),
) -> Company:
    site_id = payload.site_id or (user.site_ids[0] if user.site_ids else None)
    if not site_id:
        raise HTTPException(
            status_code=422,
            detail="site_id is required when the actor has no site scope",
        )
    if user.role is not Role.ORG_ADMIN and site_id not in user.site_ids:
        raise HTTPException(status_code=403, detail="site_id is outside the actor scope")
    company = Company(
        org_id=user.org_id,
        site_id=site_id,
        name=payload.name,
        owner_user_id=payload.owner_user_id,
        lifecycle_stage="lead",
        created_by=user.id,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(company)
    db.flush()
    _record(db, user, company, "create")
    db.commit()
    db.refresh(company)
    return company


@router.get("/companies/dedup-candidates", response_model=list[CompanyOut])
def dedup_candidates(
    name: str = Query(min_length=1, max_length=100),
    user: UserPrincipal = Depends(require("company:dedup")),
    db: Session = Depends(get_db),
) -> list[Company]:
    stmt = select(Company).where(
        Company.deleted_at.is_(None),
        Company.name.ilike(f"%{name}%"),
    )
    stmt = apply_company_scope(stmt, user).order_by(Company.name).limit(50)
    return list(db.execute(stmt).scalars())


@router.post("/companies/merge", response_model=CompanyOut)
def merge_companies(
    payload: CompanyMerge,
    user: UserPrincipal = Depends(require("company:merge")),
    db: Session = Depends(get_db),
) -> Company:
    if payload.source_company_id == payload.target_company_id:
        raise HTTPException(status_code=422, detail="source and target must differ")
    source = _load_company(db, user, payload.source_company_id)
    target = _load_company(db, user, payload.target_company_id)
    source.deleted_at = utcnow()
    source.updated_by = user.id
    source.updated_at = utcnow()
    _record(db, user, source, "merge_out", f"merged into {target.id}")
    _record(db, user, target, "merge_in", f"absorbed {source.id}")
    db.commit()
    db.refresh(target)
    return target


@router.get("/companies/{company_id}", response_model=CompanyOut)
def get_company(
    company_id: uuid.UUID,
    user: UserPrincipal = Depends(require("company:read")),
    db: Session = Depends(get_db),
) -> Company:
    return _load_company(db, user, company_id)


@router.patch("/companies/{company_id}", response_model=CompanyOut)
def update_company(
    company_id: uuid.UUID,
    payload: CompanyUpdate,
    user: UserPrincipal = Depends(require("company:update")),
    db: Session = Depends(get_db),
) -> Company:
    company = _load_company(db, user, company_id)
    assert_can_edit_owned(company, user)
    changes: list[str] = []
    if payload.name is not None and payload.name != company.name:
        company.name = payload.name
        changes.append("name")
    if payload.owner_user_id is not None and payload.owner_user_id != company.owner_user_id:
        company.owner_user_id = payload.owner_user_id
        changes.append("owner_user_id")
    if payload.site_id is not None and payload.site_id != company.site_id:
        if user.role is not Role.ORG_ADMIN and payload.site_id not in user.site_ids:
            raise HTTPException(status_code=403, detail="site_id is outside the actor scope")
        company.site_id = payload.site_id
        changes.append("site_id")
    company.updated_by = user.id
    company.updated_at = utcnow()
    _record(db, user, company, "update", ",".join(changes) or "no-op")
    db.commit()
    db.refresh(company)
    return company


@router.delete("/companies/{company_id}", status_code=204)
def delete_company(
    company_id: uuid.UUID,
    user: UserPrincipal = Depends(require("company:delete")),
    db: Session = Depends(get_db),
) -> Response:
    company = _load_company(db, user, company_id)
    company.deleted_at = utcnow()
    company.updated_by = user.id
    company.updated_at = utcnow()
    _record(db, user, company, "delete")
    db.commit()
    return Response(status_code=204)


@router.post("/companies/{company_id}/restore", response_model=CompanyOut)
def restore_company(
    company_id: uuid.UUID,
    user: UserPrincipal = Depends(require("company:restore")),
    db: Session = Depends(get_db),
) -> Company:
    company = _load_company(db, user, company_id, expect_deleted=True)
    company.deleted_at = None
    company.updated_by = user.id
    company.updated_at = utcnow()
    _record(db, user, company, "restore")
    db.commit()
    db.refresh(company)
    return company


@router.post("/companies/{company_id}/lifecycle", response_model=CompanyOut)
def change_lifecycle(
    company_id: uuid.UUID,
    payload: CompanyLifecycle,
    user: UserPrincipal = Depends(require("company:lifecycle")),
    db: Session = Depends(get_db),
) -> Company:
    company = _load_company(db, user, company_id)
    assert_can_edit_owned(company, user)
    previous = company.lifecycle_stage
    company.lifecycle_stage = payload.stage
    company.updated_by = user.id
    company.updated_at = utcnow()
    _record(db, user, company, "lifecycle", f"{previous} -> {payload.stage}")
    db.commit()
    db.refresh(company)
    return company


@router.post("/companies/{company_id}/health-score", response_model=CompanyOut)
def write_health_score(
    company_id: uuid.UUID,
    payload: CompanyHealthScore,
    user: UserPrincipal = Depends(require("company:health_score")),
    db: Session = Depends(get_db),
) -> Company:
    company = _load_company(db, user, company_id)
    company.health_score = payload.score
    company.updated_by = user.id
    company.updated_at = utcnow()
    _record(db, user, company, "health_score", f"score={payload.score}")
    db.commit()
    db.refresh(company)
    return company


@router.get("/companies/{company_id}/history", response_model=list[CompanyHistoryOut])
def company_history(
    company_id: uuid.UUID,
    user: UserPrincipal = Depends(require("company:history")),
    db: Session = Depends(get_db),
) -> list[CompanyHistory]:
    company = _load_company(db, user, company_id)
    stmt = select(CompanyHistory).where(CompanyHistory.company_id == company.id)
    stmt = apply_company_scope(stmt, user).order_by(
        CompanyHistory.created_at, CompanyHistory.id
    )
    return list(db.execute(stmt).scalars())
