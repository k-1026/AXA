"""대시보드 A 묶음 집계 API (11/30, docs/대시보드-A-집계-설계-2026-11-30.md 5절).

GET /tenant/analytics/{inflow,booking,aftercare,revenue,share} — 우리 병원 것만, 소표본은 서버에서 숨김, 다른 병원 숫자 X.
요청·이벤트·답장은 시각을 정해 모델로 직접 넣음 (한국 날짜 경계·진료시간 계산을 정확히 보려고).
"""

import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.orm import Session

from core.security import create_access_token
from modules.booking.models import BookingEvent, BookingRequest, Reply

from test_booking_tenant import _patient, _staff_headers, _tenant

KST = ZoneInfo("Asia/Seoul")
NOV = "from=2026-11-01&to=2026-11-30"


def kst(y, m, d, h, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=KST)


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


def _req(db, t, p, created, *, lang="zh-TW", treatment="laser_toning", slots=None, status="pending") -> BookingRequest:
    r = BookingRequest(
        patient_id=p.id, tenant_id=t.id, hospital_id=t.hospital_id, status=status, lang=lang, nationality="TW",
        contact_method="email", preferred_slots=["2026-12-07T01:00:00Z"] if slots is None else slots,
        department_code="dermatology", treatment=treatment, visa_needed=False, patient_timezone="Asia/Taipei",
        created_at=created.astimezone(timezone.utc),
    )
    db.add(r)
    db.flush()
    return r


def _ev(db, r, to_status, at, actor="staff", reason=None):
    db.add(BookingEvent(request_id=r.id, from_status=None, to_status=to_status, actor_type=actor, actor_id=None,
                        reason=reason, created_at=at.astimezone(timezone.utc)))


def _reply(db, r, at):
    db.add(Reply(request_id=r.id, kind="free", text_ko="네, 가능합니다", sent_at=at.astimezone(timezone.utc),
                 created_at=at.astimezone(timezone.utc)))


def _get(client, t, path):
    res = client.get(f"/api/v1/tenant/analytics/{path}", headers=_staff_headers(t))
    assert res.status_code == 200, res.json()
    return res.json()


# ---------- inflow ----------


def test_inflow_languages_suppress_under_5(client, db):
    t, p = _tenant(db), _patient(db)
    for i in range(6):
        r = _req(db, t, p, kst(2026, 11, 10 + i, 10))
        if i < 2:
            _ev(db, r, "confirmed", kst(2026, 11, 10 + i, 12))
    for i in range(2):
        _req(db, t, p, kst(2026, 11, 20 + i, 10), lang="ja")
    db.commit()
    r = _get(client, t, f"inflow?{NOV}")
    assert {"lang": "zh-TW", "consults": 6, "bookings": 2} in r["languages"]
    assert {"lang": "ja", "consults": None, "bookings": None} in r["languages"]
    assert "languages.ja" in r["suppressed"] and "languages.zh-TW" not in r["suppressed"]
    assert r["period"]["from"] == "2026-11-01" and r["period"]["to"] == "2026-11-30"


def test_inflow_only_my_tenant(client, db):
    mine, other, p = _tenant(db), _tenant(db, "다른 병원", 9002), _patient(db)
    for i in range(5):
        _req(db, mine, p, kst(2026, 11, 3 + i, 10), lang="en")
    for i in range(10):
        _req(db, other, p, kst(2026, 11, 3 + i, 11), lang="en")
    db.commit()
    assert _get(client, mine, f"inflow?{NOV}")["languages"] == [{"lang": "en", "consults": 5, "bookings": 0}]


def test_inflow_kst_month_boundary(client, db):
    t, p = _tenant(db), _patient(db)
    for i in range(4):
        _req(db, t, p, kst(2026, 11, 3 + i, 10), lang="en")
    _req(db, t, p, datetime(2026, 11, 30, 14, 30, tzinfo=timezone.utc), lang="en")  # 한국 11/30 23:30 → 11월
    _req(db, t, p, datetime(2026, 11, 30, 15, 10, tzinfo=timezone.utc), lang="en")  # 한국 12/1 00:10 → 12월
    db.commit()
    assert _get(client, t, f"inflow?{NOV}")["languages"] == [{"lang": "en", "consults": 5, "bookings": 0}]
    dec = _get(client, t, "inflow?from=2026-12-01&to=2026-12-01")
    assert dec["languages"] == [{"lang": "en", "consults": None, "bookings": None}]


def test_inflow_treatments_consults_and_null_views(client, db):
    t, p = _tenant(db), _patient(db)
    for i in range(6):
        _req(db, t, p, kst(2026, 11, 3 + i, 10))
    for i in range(2):
        _req(db, t, p, kst(2026, 11, 12 + i, 10), treatment="botox")
    db.commit()
    tr = _get(client, t, f"inflow?{NOV}")["treatments"]
    assert tr[0] == {"treatment": "laser_toning", "consults": 6, "views": None}
    assert tr[1] == {"treatment": "botox", "consults": 2, "views": None}


# ---------- booking ----------


def test_booking_first_reply_clinic_minutes(client, db):
    t, p = _tenant(db), _patient(db)  # 진료시간 행 없음 → 평일 09:00~18:00 · 점심 12:30~13:30
    r1 = _req(db, t, p, kst(2026, 11, 23, 10))
    _ev(db, r1, "confirmed", kst(2026, 11, 23, 11, 30))  # 90분
    r2 = _req(db, t, p, kst(2026, 11, 23, 10))
    _reply(db, r2, kst(2026, 11, 23, 10, 30))  # 30분 (뒤의 상태 변경보다 빠름)
    _ev(db, r2, "confirmed", kst(2026, 11, 23, 12))
    r3 = _req(db, t, p, kst(2026, 11, 23, 10))
    _ev(db, r3, "expired", kst(2026, 11, 23, 10, 5), actor="system")  # 시스템 변경은 응답이 아님
    _ev(db, r3, "rejected", kst(2026, 11, 23, 14), reason="fully_booked")  # 4시간 − 점심 1시간 = 180분
    _req(db, t, p, kst(2026, 11, 28, 10))  # 토요일(진료시간 밖), 응답 없음
    db.commit()
    fr = _get(client, t, f"booking?{NOV}")["firstReply"]
    assert fr == {"medianMin": 90, "prevMedianMin": None, "within1h": 33, "outsideHours": 25, "n": 3}


def test_booking_first_reply_null_under_3(client, db):
    t, p = _tenant(db), _patient(db)
    for i in range(2):
        r = _req(db, t, p, kst(2026, 11, 23 + i, 10))
        _ev(db, r, "confirmed", kst(2026, 11, 23 + i, 11))
    db.commit()
    fr = _get(client, t, f"booking?{NOV}")["firstReply"]
    assert fr["medianMin"] is None and fr["within1h"] is None and fr["n"] == 2


def test_booking_reasons_repeat_and_days(client, db):
    t, p = _tenant(db), _patient(db)
    r1 = _req(db, t, p, kst(2026, 11, 3, 10), slots=["2026-11-23T01:00:00Z"])  # 희망 월 10:00
    _ev(db, r1, "cancelled", kst(2026, 11, 4, 10), actor="patient")  # 사유 없음
    r2 = _req(db, t, p, kst(2026, 11, 3, 11), slots=["2026-11-24T01:00:00Z"])  # 화
    _ev(db, r2, "rejected", kst(2026, 11, 3, 15), reason="fully_booked")
    r3 = _req(db, t, p, kst(2026, 11, 5, 10), slots=["2026-11-28T01:00:00Z"])  # 토
    _ev(db, r3, "proposed", kst(2026, 11, 5, 11))
    _ev(db, r3, "proposed", kst(2026, 11, 6, 11))
    _ev(db, r3, "confirmed", kst(2026, 11, 7, 11), actor="patient")
    db.commit()
    r = _get(client, t, f"booking?{NOV}")
    assert r["cancelReasons"] == [{"reason": "none", "n": 1}]
    assert r["rejectReasons"] == [{"reason": "fully_booked", "n": 1}]
    assert r["repeatChanges"] == 1
    days = {d["day"]: d for d in r["preferredDays"]}
    assert [d["day"] for d in r["preferredDays"]] == ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    assert days["mon"] == {"day": "mon", "req": 1, "ok": 0} and days["sat"] == {"day": "sat", "req": 1, "ok": 1}


def test_preferred_days_skips_bad_slots(client, db):
    t, p = _tenant(db), _patient(db)
    _req(db, t, p, kst(2026, 11, 3, 10), slots=[])
    _req(db, t, p, kst(2026, 11, 3, 11), slots=["not-a-date"])
    db.commit()
    assert all(d["req"] == 0 for d in _get(client, t, f"booking?{NOV}")["preferredDays"])


def test_analytics_tabs_auth(client, db):
    t = _tenant(db)
    for path in ("inflow", "booking"):
        assert client.get(f"/api/v1/tenant/analytics/{path}").status_code == 401
        patient = create_access_token(str(uuid.uuid4()), "patient", session_id=str(uuid.uuid4()))
        assert client.get(f"/api/v1/tenant/analytics/{path}", headers={"Authorization": f"Bearer {patient}"}).status_code == 403
        bad = client.get(f"/api/v1/tenant/analytics/{path}?from=2026-11-30&to=2026-11-01", headers=_staff_headers(t))
        assert (bad.status_code, bad.json()["code"]) == (422, "validation")
