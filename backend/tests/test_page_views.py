"""병원 상세 페이지 조회 기록 (page_events) → 대시보드 "상세페이지 방문자" (11/27)"""

import uuid
from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.security import create_access_token
from db_rows import demo_hospital
from modules.booking import analytics
from modules.pageview import service
from modules.pageview.models import PageEvent
from modules.tenant.models import Tenant

KEY_A = "a" * 32
KEY_B = "b" * 32


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


def _tenant(db: Session, hospital_id: int) -> Tenant:
    demo_hospital(db, hospital_id)
    t = Tenant(hospital_id=hospital_id, display_name=f"가상 {hospital_id}", requests_enabled=True, registration_no="DEMO-0001")
    db.add(t)
    db.commit()
    return t


def test_same_visitor_same_day_counts_once(db):
    demo_hospital(db, 9001)
    day = date(2026, 11, 27)
    assert service.record_view(db, "DEMO-9001", KEY_A, "ja", today=day) is True
    assert service.record_view(db, "DEMO-9001", KEY_A, "ja", today=day) is False  # 새로고침
    assert service.record_view(db, "DEMO-9001", KEY_B, None, today=day) is True  # 다른 방문자
    assert service.record_view(db, "DEMO-9001", KEY_A, "ja", today=date(2026, 11, 28)) is True  # 다음 날
    assert service.count_views(db, 9001, day, day) == 2
    assert service.count_views(db, 9001, day, date(2026, 11, 28)) == 3


def test_no_personal_data_columns():
    cols = {c.name for c in PageEvent.__table__.columns}
    assert cols == {"id", "hospital_id", "type", "target", "visitor_key", "day", "lang", "created_at"}  # 환자 id·IP·기기 없음 (target = 버튼·진료항목 코드, 0021)


def test_api_records_without_login_and_validates(client, db):
    demo_hospital(db, 9001)
    db.commit()
    ok = client.post("/api/v1/hospitals/page-views", json={"hospital": "DEMO-9001", "visitor_key": KEY_A, "lang": "vi"})
    assert ok.status_code == 204
    again = client.post("/api/v1/hospitals/page-views", json={"hospital": "DEMO-9001", "visitor_key": KEY_A})
    assert again.status_code == 204
    assert db.scalar(select(PageEvent.lang).where(PageEvent.visitor_key == KEY_A)) == "vi"
    assert len(db.scalars(select(PageEvent)).all()) == 1
    assert client.post("/api/v1/hospitals/page-views", json={"hospital": "NOPE", "visitor_key": KEY_A}).status_code == 404
    for bad in ({"hospital": "DEMO-9001", "visitor_key": "short"}, {"hospital": "DEMO-9001", "visitor_key": "x" * 20 + "!"}):
        assert client.post("/api/v1/hospitals/page-views", json=bad).status_code == 422


def test_dashboard_views_are_my_hospital_only_with_prev_period(client, db):
    t, _other = _tenant(db, 9001), _tenant(db, 9002)
    for i, d in enumerate([date(2026, 11, 2), date(2026, 11, 2), date(2026, 11, 20)]):
        service.record_view(db, "DEMO-9001", f"{i:032d}", None, today=d)
    service.record_view(db, "DEMO-9001", KEY_A, None, today=date(2026, 10, 20))  # 지난 기간 (10/16~10/31)
    service.record_view(db, "DEMO-9002", KEY_B, None, today=date(2026, 11, 2))  # 다른 병원

    s = analytics.summary(db, t.id, date(2026, 11, 1), date(2026, 11, 16), today=date(2026, 11, 16))
    views = next(k for k in s["kpi"] if k["key"] == "views")
    assert (views["now"], views["prev"]) == (2, 1)
    assert "views" not in s["suppressed"]

    series = analytics.series(db, t.id, date(2026, 11, 1), date(2026, 11, 27))
    assert sum(b["now"]["views"] for b in series["buckets"]) == 3
    assert series["buckets"][0]["now"]["views"] == 2  # 11/1~11/3

    token = create_access_token(str(uuid.uuid4()), "staff", tenant_id=str(t.id))
    body = client.get("/api/v1/tenant/analytics/summary?from=2026-11-01&to=2026-11-27", headers={"Authorization": f"Bearer {token}"}).json()
    assert next(k for k in body["kpi"] if k["key"] == "views")["now"] == 3


def test_series_daily_one_point_per_day(client, db):
    t = _tenant(db, 9001)
    service.record_view(db, "DEMO-9001", KEY_A, None, today=date(2026, 11, 2))
    service.record_view(db, "DEMO-9001", KEY_B, None, today=date(2026, 11, 2))
    s = analytics.series(db, t.id, date(2026, 11, 1), date(2026, 11, 27), daily=True)
    assert s["size"] == 1 and len(s["buckets"]) == 27
    assert [b["now"]["views"] for b in s["buckets"][:3]] == [0, 2, 0]
    h = {"Authorization": "Bearer " + create_access_token(str(uuid.uuid4()), "staff", tenant_id=str(t.id))}
    assert client.get("/api/v1/tenant/analytics/series?from=2026-11-01&to=2026-11-27&daily=true", headers=h).json()["size"] == 1
    assert client.get("/api/v1/tenant/analytics/series?from=2026-08-01&to=2026-11-27&daily=true", headers=h).status_code == 422


# ---------- 상세 버튼·관심 진료항목 기록 (11/30 B·C 묶음, 리비전 0021) ----------

def test_click_counts_once_per_target_per_day(db):
    demo_hospital(db, 9001)
    day = date(2026, 11, 30)
    assert service.record_event(db, "DEMO-9001", KEY_A, "en", "view", today=day) is True
    assert service.record_event(db, "DEMO-9001", KEY_A, "en", "click", "call", today=day) is True
    assert service.record_event(db, "DEMO-9001", KEY_A, "en", "click", "call", today=day) is False  # 같은 버튼 두 번
    assert service.record_event(db, "DEMO-9001", KEY_A, "en", "click", "homepage", today=day) is True
    rows = {(e.type, e.target) for e in db.scalars(select(PageEvent))}
    assert rows == {("view", ""), ("click", "call"), ("click", "homepage")}


def test_interest_needs_known_treatment(client, db):
    demo_hospital(db, 9001)
    db.commit()
    url = "/api/v1/hospitals/page-views"
    base = {"hospital": "DEMO-9001", "visitor_key": KEY_A, "lang": "ja"}
    assert client.post(url, json={**base, "type": "interest", "target": "botox"}).status_code == 204
    assert client.post(url, json={**base, "type": "click", "target": "reserve"}).status_code == 204
    for bad in ({"type": "interest", "target": "unknown"}, {"type": "interest", "target": ""},
                {"type": "click", "target": "botox"}, {"type": "view", "target": "call"}, {"type": "share", "target": ""}):
        assert client.post(url, json={**base, **bad}).status_code == 422, bad
    assert {(e.type, e.target) for e in db.scalars(select(PageEvent))} == {("interest", "botox"), ("click", "reserve")}


def test_views_count_ignores_clicks_and_interest(db):
    h = demo_hospital(db, 9001)
    day = date(2026, 11, 30)
    service.record_event(db, "DEMO-9001", KEY_A, None, "view", today=day)
    service.record_event(db, "DEMO-9001", KEY_A, None, "click", "call", today=day)
    service.record_event(db, "DEMO-9001", KEY_B, None, "click", "email", today=day)
    service.record_event(db, "DEMO-9001", KEY_B, None, "interest", "lasik", today=day)
    assert service.count_views(db, h.id, day, day) == 1
    assert service.views_per_day(db, h.id, day, day) == {day: 1}
    assert service.count_views_by_hospital(db, day, day) == {h.id: 1}
