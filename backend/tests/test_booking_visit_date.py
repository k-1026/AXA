"""방문 완료·노쇼는 예약한 날(한국 날짜)부터 (12/2 점검: 12/9 예약을 12/2에 방문 완료 → 결제 확인·별점까지 됐음)"""

from datetime import date, datetime, timezone

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.errors import AppError
from modules.booking import service
from modules.booking.models import BookingEvent
from test_booking_tenant import _data, _patient, _tenant

SLOT = datetime(2026, 11, 16, 2, 0, tzinfo=timezone.utc)  # 한국 11/16 오전 11시
SLOT_ISO = "2026-11-16T02:00:00Z"


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


def _confirmed(db):
    t = _tenant(db)
    r = service.create_request(db, _patient(db).id, t.id, _data(preferred_slots=[SLOT_ISO]))
    service.staff_act(db, t.id, "s", r.id, "confirm", SLOT)
    return t, r


def _today(monkeypatch, d: date):
    monkeypatch.setattr(service, "_today_kst", lambda: d)


@pytest.mark.parametrize("action", ["visited", "no_show"])
def test_예약한_날_전에는_방문_완료_노쇼_안_됨(db, monkeypatch, action):
    t, r = _confirmed(db)
    _today(monkeypatch, date(2026, 11, 15))
    events = db.scalar(select(func.count()).select_from(BookingEvent).where(BookingEvent.request_id == r.id))
    with pytest.raises(AppError) as e:
        service.staff_act(db, t.id, "s", r.id, action)
    assert (e.value.status_code, e.value.code) == (409, "booking.invalid_transition")
    assert e.value.detail["reason"] == "too_early" and e.value.detail["date"] == "2026-11-16"
    db.refresh(r)
    assert r.status == "confirmed"  # 상태·기록 그대로
    assert db.scalar(select(func.count()).select_from(BookingEvent).where(BookingEvent.request_id == r.id)) == events


@pytest.mark.parametrize("today", [date(2026, 11, 16), date(2026, 11, 20)])
def test_예약한_날부터는_방문_완료_됨_시각_전이어도(db, monkeypatch, today):
    t, r = _confirmed(db)
    _today(monkeypatch, today)  # 11/16 당일은 예약 시각(오전 11시) 전이라도 됨 — 일찍 온 환자
    assert service.staff_act(db, t.id, "s", r.id, "visited").status == "visited"


def test_결제_확인은_방문_완료_뒤라_날짜를_따로_보지_않음(db, monkeypatch):
    t, r = _confirmed(db)
    _today(monkeypatch, date(2026, 11, 16))
    service.staff_act(db, t.id, "s", r.id, "visited")
    _today(monkeypatch, date(2026, 11, 1))  # (날짜가 거꾸로 가도) visited → paid는 막지 않음
    assert service.staff_act(db, t.id, "s", r.id, "paid", amount=100000, method="card").status == "paid"
