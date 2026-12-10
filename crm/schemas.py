"""Pydantic request/response models."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

LifecycleStage = Literal["lead", "qualified", "active", "dormant", "churned"]


class CompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    org_id: str
    site_id: str
    name: str
    owner_user_id: str
    lifecycle_stage: str
    health_score: int | None
    created_at: dt.datetime
    created_by: str
    updated_at: dt.datetime
    deleted_at: dt.datetime | None


class CompanyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    owner_user_id: str = Field(min_length=1, max_length=64)
    site_id: str | None = Field(default=None, max_length=64)


class CompanyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    owner_user_id: str | None = Field(default=None, min_length=1, max_length=64)
    site_id: str | None = Field(default=None, max_length=64)


class CompanyLifecycle(BaseModel):
    stage: LifecycleStage


class CompanyHealthScore(BaseModel):
    score: int = Field(ge=0, le=100)


class CompanyMerge(BaseModel):
    source_company_id: uuid.UUID
    target_company_id: uuid.UUID


class CompanyHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    action: str
    actor_user_id: str
    note: str
    created_at: dt.datetime


class PrincipalOut(BaseModel):
    id: str
    org_id: str
    role: str
    site_ids: list[str]
