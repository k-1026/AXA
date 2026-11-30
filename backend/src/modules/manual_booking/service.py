"""수기 예약 규칙 (11/30 B·C 묶음). 병원 직원만, 우리 병원 것만 — 남의 것은 404.
플랫폼 예약 요청과 따로라 상태 흐름·알림·KPI·수수료와 무관 (병원이 표시만 바꿈)."""

import uuid
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.errors import AppError
from modules.manual_booking.models import ManualBooking

KST = ZoneInfo("Asia/Seoul")
FIELDS = ("slot", "name", "treatment", "memo", "status")


def _get(db: Session, tenant_id: uuid.UUID, booking_id: uuid.UUID) -> ManualBooking:
    m = db.get(ManualBooking, booking_id)
    if m is None or m.tenant_id != tenant_id:
        raise AppError(404, "not_found", "수기 예약을 찾을 수 없습니다")
    return m


def list_for(db: Session, tenant_id: uuid.UUID, start: date | None, end: date | None) -> list[ManualBooking]:
    """[start, end] 한국 날짜(양끝 포함, 예약 시각 기준). 둘 다 없으면 전부. 시각 순."""
    q = select(ManualBooking).where(ManualBooking.tenant_id == tenant_id)
    if start is not None:
        q = q.where(ManualBooking.slot >= datetime.combine(start, time.min, KST).astimezone(timezone.utc))
    if end is not None:
        q = q.where(ManualBooking.slot < datetime.combine(end + timedelta(days=1), time.min, KST).astimezone(timezone.utc))
    return list(db.scalars(q.order_by(ManualBooking.slot, ManualBooking.created_at)))


def create(db: Session, tenant_id: uuid.UUID, data: dict) -> ManualBooking:
    m = ManualBooking(tenant_id=tenant_id, **{k: data[k] for k in FIELDS if k in data})
    db.add(m)
    db.commit()
    db.refresh(m)
    return m


def update(db: Session, tenant_id: uuid.UUID, booking_id: uuid.UUID, data: dict) -> ManualBooking:
    m = _get(db, tenant_id, booking_id)
    for k in FIELDS:
        if k in data:
            setattr(m, k, data[k])
    db.commit()
    db.refresh(m)
    return m


def remove(db: Session, tenant_id: uuid.UUID, booking_id: uuid.UUID) -> None:
    db.delete(_get(db, tenant_id, booking_id))
    db.commit()
