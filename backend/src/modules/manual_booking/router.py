"""수기 예약 API (11/30 B·C 묶음, 직원 토큰 · 우리 병원 것만). 칸 이름은 화면 ManualBooking과 같음."""

import uuid
from datetime import date, datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_serializer, field_validator
from sqlalchemy.orm import Session

from core.db import get_db
from core.errors import AppError
from modules.booking.analytics import check_date_bounds
from core.security import StaffPrincipal, current_staff
from modules.manual_booking import service

router = APIRouter(prefix="/tenant/manual-bookings", tags=["tenant"])

Db = Annotated[Session, Depends(get_db)]
Staff = Annotated[StaffPrincipal, Depends(current_staff)]
Status = Literal["confirmed", "visited", "no_show", "cancelled"]


def _clean_name(v: str) -> str:
    if not v.strip():
        raise ValueError("이름(이니셜·호칭)을 입력하세요")
    return v.strip()


class ManualIn(BaseModel):
    slot: AwareDatetime  # 시간대 필요 (UTC로 저장)
    name: str = Field(max_length=40)
    treatment: str = Field(default="", max_length=60)
    memo: str = Field(default="", max_length=500)
    status: Status = "confirmed"

    _name = field_validator("name")(_clean_name)


class ManualPatch(BaseModel):
    slot: AwareDatetime | None = None
    name: str | None = Field(default=None, max_length=40)
    treatment: str | None = Field(default=None, max_length=60)
    memo: str | None = Field(default=None, max_length=500)
    status: Status | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, v: str | None) -> str | None:
        return None if v is None else _clean_name(v)


class ManualOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slot: datetime
    name: str
    treatment: str
    memo: str
    status: str

    @field_serializer("slot")
    def _utc(self, v: datetime) -> str:  # SQLite는 시간대 없이 돌려줌 → 항상 UTC 표시
        return (v if v.tzinfo else v.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).isoformat()


def _tenant(staff: StaffPrincipal) -> uuid.UUID:
    try:
        return uuid.UUID(staff.tenant_id)
    except (TypeError, ValueError):
        raise AppError(401, "auth.required", "로그인이 필요합니다")


@router.get("", response_model=list[ManualOut])
def list_manual(db: Db, staff: Staff, start: Annotated[date | None, Query(alias="from")] = None,
                end: Annotated[date | None, Query(alias="to")] = None):
    check_date_bounds(start, end)  # 9999-12-31 같은 날짜는 422 (전엔 500, 11/30 코드 검증)
    return service.list_for(db, _tenant(staff), start, end)


@router.post("", response_model=ManualOut, status_code=201)
def create(body: ManualIn, db: Db, staff: Staff):
    data = body.model_dump()
    data["slot"] = body.slot.astimezone(timezone.utc)
    return service.create(db, _tenant(staff), data)


@router.patch("/{booking_id}", response_model=ManualOut)
def update(booking_id: uuid.UUID, body: ManualPatch, db: Db, staff: Staff):
    data = body.model_dump(exclude_none=True)
    if body.slot is not None:
        data["slot"] = body.slot.astimezone(timezone.utc)
    return service.update(db, _tenant(staff), booking_id, data)


@router.delete("/{booking_id}", status_code=204)
def remove(booking_id: uuid.UUID, db: Db, staff: Staff) -> Response:
    service.remove(db, _tenant(staff), booking_id)
    return Response(status_code=204)
