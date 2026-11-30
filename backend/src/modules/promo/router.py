"""병원 홍보 링크 API (11/30 B·C 묶음, 직원 토큰 · 우리 병원 것만). 이번엔 저장만 — 링크별 방문 집계는 추후."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from core.db import get_db
from core.errors import AppError
from core.security import StaffPrincipal, current_staff
from modules.promo import service

router = APIRouter(prefix="/tenant/promo-links", tags=["tenant"])

Db = Annotated[Session, Depends(get_db)]
Staff = Annotated[StaffPrincipal, Depends(current_staff)]


class PromoIn(BaseModel):
    name: str = Field(max_length=30)

    @field_validator("name")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("링크 이름을 입력하세요")
        return v.strip()


class PromoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    created_at: datetime
    disabled_at: datetime | None


def _tenant(staff: StaffPrincipal) -> uuid.UUID:
    try:
        return uuid.UUID(staff.tenant_id)
    except (TypeError, ValueError):
        raise AppError(401, "auth.required", "로그인이 필요합니다")


@router.get("", response_model=list[PromoOut])
def list_links(db: Db, staff: Staff):
    return service.list_links(db, _tenant(staff))


@router.post("", response_model=PromoOut, status_code=201)
def create(body: PromoIn, db: Db, staff: Staff):
    return service.create(db, _tenant(staff), body.name)


@router.post("/{link_id}/disable", response_model=PromoOut)
def disable(link_id: int, db: Db, staff: Staff):
    return service.disable(db, _tenant(staff), link_id)
