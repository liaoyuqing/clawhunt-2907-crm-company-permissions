"""Deterministic fictional seed data (no real company or personal data).

Two orgs, three sites, four live companies in org-alpha, two soft-deleted,
two companies in org-beta. UUIDs are uuid5 of a fixed namespace so README
examples and tests can refer to the same ids.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from crm.models import Company, CompanyHistory, utcnow

DEMO_NAMESPACE = uuid.UUID("6f6a1f4d-2f1b-5c47-9d1e-0f4b6c8d2a11")


def demo_id(key: str) -> uuid.UUID:
    return uuid.uuid5(DEMO_NAMESPACE, key)


DEMO_COMPANIES: list[dict] = [
    {
        "key": "A1",
        "org_id": "org-alpha",
        "site_id": "site-north",
        "name": "示例企业甲（虚构）",
        "owner_user_id": "u-am1",
        "lifecycle_stage": "active",
        "health_score": 82,
        "deleted": False,
    },
    {
        "key": "A2",
        "org_id": "org-alpha",
        "site_id": "site-north",
        "name": "示例企业乙（虚构）",
        "owner_user_id": "u-am2",
        "lifecycle_stage": "qualified",
        "health_score": 61,
        "deleted": False,
    },
    {
        "key": "A3",
        "org_id": "org-alpha",
        "site_id": "site-south",
        "name": "示例企业丙（虚构）",
        "owner_user_id": "u-am3",
        "lifecycle_stage": "active",
        "health_score": 74,
        "deleted": False,
    },
    {
        "key": "A4",
        "org_id": "org-alpha",
        "site_id": "site-south",
        "name": "示例企业丁（虚构）",
        "owner_user_id": "u-am4",
        "lifecycle_stage": "lead",
        "health_score": None,
        "deleted": False,
    },
    {
        "key": "A5",
        "org_id": "org-alpha",
        "site_id": "site-north",
        "name": "示例企业戊（虚构，已删除）",
        "owner_user_id": "u-am1",
        "lifecycle_stage": "dormant",
        "health_score": 40,
        "deleted": True,
    },
    {
        "key": "A6",
        "org_id": "org-alpha",
        "site_id": "site-south",
        "name": "示例企业己（虚构，已删除）",
        "owner_user_id": "u-am3",
        "lifecycle_stage": "churned",
        "health_score": 12,
        "deleted": True,
    },
    {
        "key": "B1",
        "org_id": "org-beta",
        "site_id": "site-east",
        "name": "示例企业庚（虚构）",
        "owner_user_id": "u-am-b1",
        "lifecycle_stage": "active",
        "health_score": 66,
        "deleted": False,
    },
    {
        "key": "B2",
        "org_id": "org-beta",
        "site_id": "site-east",
        "name": "示例企业辛（虚构）",
        "owner_user_id": "u-am-b1",
        "lifecycle_stage": "lead",
        "health_score": None,
        "deleted": False,
    },
]


def seed_demo_data(db: Session, force: bool = False) -> None:
    """Insert the fictional rows once. *force* skips the emptiness check."""
    if not force and db.execute(select(Company.id).limit(1)).first() is not None:
        return
    now = utcnow()
    for row in DEMO_COMPANIES:
        company = Company(
            id=demo_id(row["key"]),
            org_id=row["org_id"],
            site_id=row["site_id"],
            name=row["name"],
            owner_user_id=row["owner_user_id"],
            lifecycle_stage=row["lifecycle_stage"],
            health_score=row["health_score"],
            created_at=now,
            created_by=row["owner_user_id"],
            updated_at=now,
            deleted_at=now if row["deleted"] else None,
        )
        db.add(company)
        db.add(
            CompanyHistory(
                id=demo_id(f"history-{row['key']}"),
                org_id=row["org_id"],
                site_id=row["site_id"],
                company_id=company.id,
                action="seed",
                actor_user_id=row["owner_user_id"],
                note="demo seed",
                created_at=now,
            )
        )
    db.commit()
