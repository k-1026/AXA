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


# ---------- revenue ----------


def _months_back(n: int) -> list[str]:
    """이번 달(한국)을 포함해 n개월 "YYYY-MM", 오래된 달부터"""
    today = datetime.now(KST).date()
    y, m, out = today.year, today.month, []
    for _ in range(n):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return out[::-1]


def _paid(db, t, p, month: str, amount: int, status="paid"):
    y, m = int(month[:4]), int(month[5:])
    r = _req(db, t, p, kst(y, m, 2, 10), status=status)
    r.confirmed_slot = kst(y, m, 5, 11).astimezone(timezone.utc)
    r.paid_amount, r.paid_method = (amount, "card") if status == "paid" else (None, None)


def test_revenue_months_zero_filled(client, db):
    t, p = _tenant(db), _patient(db)
    three = _months_back(3)
    _paid(db, t, p, three[1], 500000)
    _paid(db, t, p, three[1], 300000)
    _paid(db, t, p, three[2], 200000)
    _paid(db, t, p, three[2], 0, status="visited")  # 결제 금액 입력 전 → 안 셈
    db.commit()
    m = _get(client, t, "revenue?months=3")["months"]
    assert [x["month"] for x in m] == three
    assert m[0] == {"month": three[0], "revenue": 0, "count": 0}
    assert m[1] == {"month": three[1], "revenue": 800000, "count": 2}
    assert m[2] == {"month": three[2], "revenue": 200000, "count": 1}


def test_revenue_months_range(client, db):
    t = _tenant(db)
    for bad in (0, 25):
        assert client.get(f"/api/v1/tenant/analytics/revenue?months={bad}", headers=_staff_headers(t)).status_code == 422


# ---------- share ----------


def _dept(db, hospital_id: int, code: str):
    from modules.hospital.models import Department, HospitalDepartment
    if db.get(Department, code) is None:
        db.add(Department(code=code))
        db.flush()
    db.add(HospitalDepartment(hospital_id=hospital_id, dept_code=code))


def _views(db, hospital_id: int, n: int, day=None):
    from datetime import date

    from modules.pageview.models import PageEvent
    for i in range(n):
        db.add(PageEvent(hospital_id=hospital_id, type="view", visitor_key=f"v{hospital_id}x{i:04d}abcdefgh",
                         day=day or date(2026, 11, 10), lang="en"))


def test_share_ratio_only(client, db):
    from db_rows import demo_hospital
    mine, p = _tenant(db), _patient(db)
    others = [_tenant(db, f"다른 병원 {h}", h) for h in (9002, 9003, 9004)]
    demo_hospital(db, 9005)
    for h in (9001, 9002, 9003, 9004):
        _dept(db, h, "dermatology")
    _dept(db, 9005, "internal")
    _views(db, 9001, 10), _views(db, 9002, 10), _views(db, 9003, 10), _views(db, 9004, 10), _views(db, 9005, 20)
    for i in range(2):
        _req(db, mine, p, kst(2026, 11, 3 + i, 10))
    for t in others:
        for i in range(2):
            _req(db, t, p, kst(2026, 11, 3 + i, 11))
    db.commit()
    r = _get(client, mine, f"share?{NOV}&dept=dermatology")
    assert set(r) == {"period", "dept", "views", "requests", "deptViews", "suppressed"}  # 다른 병원 숫자 없음
    assert r["dept"] == "dermatology" and r["views"] == 16.7 and r["deptViews"] == 25.0 and r["requests"] == 25.0
    assert r["suppressed"] == []


def test_share_hides_when_few_other_hospitals(client, db):
    # 비교 집단에 다른 병원이 1~2곳이면 우리 숫자(홈 KPI)와 비율로 그 병원 숫자를 그대로 계산할 수 있음 → 숨김 (11/30 최종 검토)
    mine, other, p = _tenant(db), _tenant(db, "다른 병원", 9002), _patient(db)
    _dept(db, 9001, "dermatology"), _dept(db, 9002, "dermatology")
    _views(db, 9001, 10), _views(db, 9002, 40)
    for i in range(2):
        _req(db, mine, p, kst(2026, 11, 3 + i, 10))
    for i in range(6):
        _req(db, other, p, kst(2026, 11, 3 + i, 11))
    db.commit()
    r = _get(client, mine, f"share?{NOV}&dept=dermatology")
    assert r["views"] is None and r["deptViews"] is None and r["requests"] is None
    assert {"views", "deptViews", "requests"} <= set(r["suppressed"])


def test_share_null_when_small(client, db):
    mine, p = _tenant(db), _patient(db)
    _dept(db, 9001, "dermatology")
    _views(db, 9001, 29)
    db.commit()
    r = _get(client, mine, f"share?{NOV}")
    assert r["views"] is None and r["deptViews"] is None and r["requests"] is None
    assert {"views", "deptViews", "requests"} <= set(r["suppressed"])


def test_share_unknown_dept_and_empty_platform(client, db):
    t = _tenant(db)
    db.commit()
    r = _get(client, t, f"share?{NOV}&dept=zzz")
    assert r["dept"] is None and r["views"] is None and r["deptViews"] is None and r["requests"] is None


# ---------- aftercare ----------


def _thread(db, t, p, created, tags, first_reply_min=None):
    from datetime import timedelta

    from modules.aftercare.models import AftercareMessage, AftercareThread
    r = _req(db, t, p, created, status="visited")
    th = AftercareThread(request_id=r.id, tenant_id=t.id, status="new", tags=tags, created_at=created.astimezone(timezone.utc))
    db.add(th)
    db.flush()
    db.add(AftercareMessage(thread_id=th.id, sender="patient", text_original="還有點紅", created_at=created.astimezone(timezone.utc)))
    if first_reply_min is not None:
        at = (created + timedelta(minutes=first_reply_min)).astimezone(timezone.utc)
        db.add(AftercareMessage(thread_id=th.id, sender="staff", text_original="연고를 바르세요", created_at=at))


def test_aftercare_keywords_and_first_reply(client, db):
    t, p = _tenant(db), _patient(db)
    _thread(db, t, p, kst(2026, 11, 23, 10), ["붓기", "통역"], 30)
    _thread(db, t, p, kst(2026, 11, 24, 10), ["붓기"], 60)
    _thread(db, t, p, kst(2026, 11, 25, 10), [], 90)
    _thread(db, t, p, kst(2026, 10, 20, 10), ["붓기"])  # 지난 기간
    db.commit()
    r = _get(client, t, f"aftercare?{NOV}")
    assert r["keywords"][0] == {"tag": "붓기", "now": 2, "prev": 1}
    assert {"tag": "통역", "now": 1, "prev": 0} in r["keywords"]
    assert r["firstReply"] == {"avgMin": 60, "n": 3} and "firstReply" not in r["suppressed"]  # 만족도(0건)는 숨김 목록에 있음 (11/30 B·C)


def test_aftercare_first_reply_null_under_3(client, db):
    t, p = _tenant(db), _patient(db)
    _thread(db, t, p, kst(2026, 11, 23, 10), ["붓기"], 30)
    _thread(db, t, p, kst(2026, 11, 24, 10), ["붓기"])  # 아직 병원 답 없음
    db.commit()
    r = _get(client, t, f"aftercare?{NOV}")
    assert r["firstReply"] == {"avgMin": None, "n": 1} and "firstReply" in r["suppressed"]
