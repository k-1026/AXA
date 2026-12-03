"""대시보드 시연 데이터 스크립트 (backend/scripts/seed_dashboard_demo.py, 11/30 — docs/대시보드-A-집계-설계-2026-11-30.md 7절).

가상 병원에만 · 같은 결과 · 넣은 것만 지움 · 처리 전 요청 병원당 2건 이하 · 알림 없음 · 국적 KR·언어 ko 없음.
"""

import importlib.util
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from db_rows import demo_hospital, demo_partner
from modules.booking.models import BookingRequest
from modules.notification.models import Notification, StaffNotification
from modules.pageview.models import PageEvent
from modules.patient.models import Patient
from modules.question.models import BookingQuestion
from modules.satisfaction.models import Satisfaction
from modules.tenant.models import Tenant

TODAY = date(2026, 11, 30)


@pytest.fixture
def seed():
    path = Path(__file__).resolve().parents[1] / "scripts" / "seed_dashboard_demo.py"
    spec = importlib.util.spec_from_file_location("seed_dashboard_demo", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


def _demo(db):
    demo_partner(db, 9001, ("dermatology",))
    demo_partner(db, 9002, ("dermatology",))


def _real(db) -> Tenant:
    """가상 병원이 아닌 병원 + 그 병원 요청 1건 (시연 스크립트가 건드리면 안 됨)"""
    h = demo_hospital(db, 1234)
    h.is_demo = False
    t = Tenant(hospital_id=1234, display_name="실제 병원(테스트)", requests_enabled=True)
    p = Patient(email="someone@example.test", password_hash="x", age14_confirmed_at=datetime(2026, 11, 1, tzinfo=timezone.utc))
    db.add_all([t, p])
    db.flush()
    db.add(BookingRequest(patient_id=p.id, tenant_id=t.id, hospital_id=1234, status="pending", lang="en", nationality="US",
                          contact_method="email", preferred_slots=["2026-12-07T01:00:00Z"], department_code="dermatology",
                          visa_needed=False, patient_timezone="UTC"))
    db.commit()
    return t


def test_build_twice_same_counts_and_remove(seed, db):
    _demo(db)
    a = seed.build(db, TODAY, (9001, 9002))
    b = seed.build(db, TODAY, (9001, 9002))
    assert a == b
    assert a["paid"] > 0 and a["page_events"] > 0 and a["threads"] > 0 and a["replies"] > 0
    # 11/30 B·C 묶음: 상세 버튼·관심 진료항목·방문 전 질문·만족도
    assert all(a[k] > 0 for k in ("clicks", "interests", "questions", "satisfaction")), a
    assert a["requests"] == db.scalar(select(func.count()).select_from(BookingRequest))
    assert seed.remove(db) > 0
    assert db.scalar(select(func.count()).select_from(Patient).where(Patient.email.like("dash-demo-%"))) == 0
    assert db.scalar(select(func.count()).select_from(BookingRequest)) == 0
    assert db.scalar(select(func.count()).select_from(PageEvent)) == 0


def test_build_only_demo_hospitals_and_leaves_others(seed, db):
    _demo(db)
    real = _real(db)
    seed.build(db, TODAY, (9001, 1234))
    assert db.scalar(select(func.count()).select_from(BookingRequest).where(BookingRequest.tenant_id == real.id)) == 1
    assert db.scalar(select(func.count()).select_from(PageEvent).where(PageEvent.hospital_id == 1234)) == 0
    seed.remove(db)
    assert db.scalar(select(func.count()).select_from(BookingRequest).where(BookingRequest.tenant_id == real.id)) == 1


def test_build_open_requests_at_most_2_and_no_notifications(seed, db):
    _demo(db)
    seed.build(db, TODAY, (9001, 9002))
    for hid in (9001, 9002):
        open_n = db.scalar(select(func.count()).select_from(BookingRequest).where(
            BookingRequest.hospital_id == hid, BookingRequest.status.in_(("pending", "proposed"))))
        assert open_n <= 2
    assert db.scalar(select(func.count()).select_from(Notification)) == 0
    assert db.scalar(select(func.count()).select_from(StaffNotification)) == 0


def test_build_no_kr_or_ko_and_history_spans_12_months(seed, db):
    _demo(db)
    seed.build(db, TODAY, (9001,))
    reqs = list(db.scalars(select(BookingRequest)))
    assert all(r.nationality != "KR" and r.lang != "ko" for r in reqs)
    months = {r.created_at.astimezone(timezone.utc).strftime("%Y-%m") for r in reqs}
    assert len(months) >= 12
    assert all(r.created_at <= datetime(2026, 11, 30, 15, tzinfo=timezone.utc) for r in reqs)  # 미래에 만든 요청 없음


@pytest.mark.parametrize("run_day", [date(2026, 11, 26), date(2026, 12, 1), date(2026, 12, 4)])
def test_open_requests_at_most_2_on_any_run_day(seed, db, run_day):
    # 시연 직전(12/3~4)에 다시 넣어도 처리 전 요청이 병원당 2건을 넘지 않게 (11/30 최종 검토 — 12/1엔 11건이 남았음)
    _demo(db)
    seed.build(db, run_day, (9001, 9002))
    for hid in (9001, 9002):
        open_n = db.scalar(select(func.count()).select_from(BookingRequest).where(
            BookingRequest.hospital_id == hid, BookingRequest.status.in_(("pending", "proposed"))))
        assert open_n <= 2, (run_day, hid, open_n)


def test_remove_cleans_new_tables(seed, db):
    _demo(db)
    seed.build(db, TODAY, (9001, 9002))
    seed.remove(db)
    for model in (Satisfaction, BookingQuestion):
        assert db.scalar(select(func.count()).select_from(model)) == 0, model
    assert db.scalar(select(func.count()).select_from(PageEvent).where(PageEvent.type != "view")) == 0


def test_new_records_use_known_codes(seed, db):
    from modules.hospital.treatments import ALL_TREATMENTS
    from modules.pageview.models import CLICK_TARGETS
    from modules.satisfaction.models import SAT_TAGS

    _demo(db)
    seed.build(db, TODAY, (9001,))
    ev = list(db.scalars(select(PageEvent).where(PageEvent.type != "view")))
    assert all(e.target in CLICK_TARGETS for e in ev if e.type == "click")
    assert all(e.target in ALL_TREATMENTS for e in ev if e.type == "interest")
    sats = list(db.scalars(select(Satisfaction)))
    assert all(1 <= x.score <= 5 and set(x.tags) <= set(SAT_TAGS) for x in sats)
    rated = {r.status for r in db.scalars(select(BookingRequest).where(BookingRequest.id.in_([x.request_id for x in sats])))}
    assert rated <= {"visited", "paid"}
    now = datetime(2026, 11, 30, 8, tzinfo=timezone.utc)  # 17시 KST
    assert all(x.created_at.replace(tzinfo=timezone.utc) <= now for x in sats)
    assert all(q.created_at.replace(tzinfo=timezone.utc) <= now for q in db.scalars(select(BookingQuestion)))


@pytest.mark.parametrize("run_day", [date(2026, 12, 3), date(2026, 12, 4)])
def test_demo_day_cards_not_empty(seed, db, run_day):
    # 12/4 시연 직전에 다시 넣어도 '이번 달' 만족도·버튼 카드가 "집계 전"이 아니게 (11/30 최종 검토 — 12/4엔 9001 만족도 0건이었음)
    from modules.booking import analytics

    _demo(db)
    seed.build(db, run_day, (9001, 9002))
    t = db.scalar(select(Tenant).where(Tenant.hospital_id == 9001))
    start = run_day.replace(day=1)
    sat = analytics.aftercare(db, t.id, start, run_day)["satisfaction"]
    assert sat["n"] >= 3 and sat["avg"] is not None, sat
    assert analytics.inflow(db, t.id, start, run_day)["buttons"] is not None


@pytest.mark.parametrize("run_day", [date(2026, 12, 1), date(2026, 12, 3), date(2026, 12, 4)])
def test_last_month_aftercare_tag_reaches_insight_threshold(seed, db, run_day):
    # 대시보드 "지난달 한마디"(12/1): 시연 병원 9001 사후관리 탭 카드가 뜨게 — 지난달 '붓기' 5건 이상, 그 전달보다 많음
    from modules.booking import analytics

    _demo(db)
    seed.build(db, run_day, (9001,))
    t = db.scalar(select(Tenant).where(Tenant.hospital_id == 9001))
    now = analytics.aftercare(db, t.id, date(2026, 11, 1), date(2026, 11, 30))["keywords"]
    prev = analytics.aftercare(db, t.id, date(2026, 10, 1), date(2026, 10, 31))["keywords"]
    n = {k["tag"]: k["now"] for k in now}
    p = {k["tag"]: k["now"] for k in prev}
    assert n.get("붓기", 0) >= 5, now
    assert n["붓기"] > p.get("붓기", 0), (now, prev)
    assert max(n.values()) == n["붓기"], now  # 한마디 1등이 붓기


@pytest.mark.parametrize("run_day", [date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 4)])
def test_this_month_aftercare_first_reply_is_shown_early_in_the_month(seed, db, run_day):
    # 12/1: 월초에 다시 넣어도 사후관리 처리 현황 '평균 첫 답변'이 "집계 전"이 아니게 (서버는 3건부터)
    from modules.booking import analytics

    _demo(db)
    seed.build(db, run_day, (9001,))
    t = db.scalar(select(Tenant).where(Tenant.hospital_id == 9001))
    fr = analytics.aftercare(db, t.id, date(2026, 12, 1), run_day)["firstReply"]
    assert fr["n"] >= 3 and fr["avgMin"] is not None, fr


@pytest.mark.parametrize("run_day", [date(2026, 11, 26), date(2026, 12, 3), date(2026, 12, 4)])
def test_open_requests_survive_answer_deadline_for_a_day(seed, db, run_day):
    # 12/3 결정 46: 대기·제안이 48시간 답이 없으면 만료 → 넣은 날과 다음 날(시연)까지 처리 전 요청이 남아야 함
    from datetime import time as _time, timedelta
    from zoneinfo import ZoneInfo
    from modules.booking import service as booking

    _demo(db)
    seed.build(db, run_day, (9001, 9002))
    db.commit()
    now = datetime.combine(run_day, _time(17), ZoneInfo("Asia/Seoul"))
    open_before = db.scalar(select(func.count()).select_from(BookingRequest).where(BookingRequest.status.in_(("pending", "proposed"))))
    assert open_before >= 2
    assert booking.expire_due(db, now + timedelta(hours=24)) == 0
