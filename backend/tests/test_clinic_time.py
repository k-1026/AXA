"""대시보드 집계용 진료시간 기준 분 계산 (11/30, docs/대시보드-A-집계-설계-2026-11-30.md 5-2). 화면 waitTime.tsx clinicMinutes와 같은 규칙."""

from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.orm import Session

from db_rows import demo_hospital
from modules.booking.clinic_time import FALLBACK_WEEK, DayHours, clinic_minutes, is_clinic_time, week_hours
from modules.hospital.models import HospitalHours

KST = ZoneInfo("Asia/Seoul")


def kst(y, m, d, h, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=KST)


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


def test_clinic_minutes_same_day_skips_lunch():
    # 월 2026-11-30 11:00 → 15:00, 점심 12:30~13:30 → 180분
    assert clinic_minutes(kst(2026, 11, 30, 11), kst(2026, 11, 30, 15), FALLBACK_WEEK) == 180


def test_clinic_minutes_overnight_and_weekend():
    # 금 17:00 → 월 10:00 = 금 60분 + 월 60분 (토·일 휴무)
    assert clinic_minutes(kst(2026, 11, 27, 17), kst(2026, 11, 30, 10), FALLBACK_WEEK) == 120


def test_clinic_minutes_before_open_and_reversed():
    assert clinic_minutes(kst(2026, 11, 30, 7), kst(2026, 11, 30, 9, 30), FALLBACK_WEEK) == 30
    assert clinic_minutes(kst(2026, 11, 30, 10), kst(2026, 11, 30, 9), FALLBACK_WEEK) == 0


def test_clinic_minutes_accepts_utc_values():
    # DB 값은 UTC — 월 KST 10:00 = UTC 01:00 → 11:00 KST = 60분
    a = datetime(2026, 11, 30, 1, tzinfo=timezone.utc)
    b = datetime(2026, 11, 30, 2, tzinfo=timezone.utc)
    assert clinic_minutes(a, b, FALLBACK_WEEK) == 60


def _hours(db, hid, day, order, state, open_=None, close=None, lunch=(None, None)):
    db.add(HospitalHours(hospital_id=hid, day=day, day_order=order, open_time=open_, close_time=close,
                         lunch_start=lunch[0], lunch_end=lunch[1], state=state, source="test",
                         checked_at=datetime(2026, 11, 1, tzinfo=timezone.utc)))


def test_week_hours_from_rows(db):
    h = demo_hospital(db, 9001)
    _hours(db, h.id, "mon", 0, "open", time(10), time(19), (time(13), time(14)))
    _hours(db, h.id, "sat", 5, "closed")
    _hours(db, h.id, "wed", 2, "unknown")
    db.commit()
    w = week_hours(db, h.id)
    assert w[0] == DayHours(time(10), time(19), (time(13), time(14)))
    assert w[5] is None and w[2] is None and w[1] is None  # 휴진 · 모름 · 행 없음


def test_week_hours_fallback_when_no_rows(db):
    h = demo_hospital(db, 9003)
    db.commit()
    assert week_hours(db, h.id) == FALLBACK_WEEK


def test_is_clinic_time():
    assert is_clinic_time(kst(2026, 11, 30, 10), FALLBACK_WEEK)
    assert not is_clinic_time(kst(2026, 11, 30, 12, 45), FALLBACK_WEEK)  # 점심
    assert not is_clinic_time(kst(2026, 11, 29, 10), FALLBACK_WEEK)  # 일요일
