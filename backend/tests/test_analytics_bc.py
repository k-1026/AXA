"""대시보드 B·C 묶음 집계 (11/30): 상세 버튼·관심 진료항목(inflow), 방문 전 질문 주제(inflow), 만족도(aftercare).
설계 docs/대시보드-BC-설계-2026-11-30.md 7절 — 버튼·관심은 기간 안 방문 30회 미만이면 숨김, 만족도는 3건 미만이면 숨김."""

from datetime import date, timezone

from modules.pageview.models import PageEvent
from modules.question.models import BookingQuestion
from modules.satisfaction.models import Satisfaction
from test_analytics_tabs import _get, _req, db, kst  # noqa: F401 — db fixture
from test_booking_tenant import _patient, _tenant

NOV = "from=2026-11-01&to=2026-11-30"


def _events(db, hospital_id, n_views, day=date(2026, 11, 20), clicks=(), interests=()):
    for i in range(n_views):
        db.add(PageEvent(hospital_id=hospital_id, type="view", target="", visitor_key=f"v{i:031d}", day=day))
    for i, target in enumerate(clicks):
        db.add(PageEvent(hospital_id=hospital_id, type="click", target=target, visitor_key=f"c{i:031d}", day=day))
    for i, target in enumerate(interests):
        db.add(PageEvent(hospital_id=hospital_id, type="interest", target=target, visitor_key=f"i{i:031d}", day=day))
    db.commit()


def test_buttons_and_interest_counts(client, db):
    t, p = _tenant(db), _patient(db)
    _events(db, t.hospital_id, 30, clicks=("call", "call", "call", "homepage"), interests=("botox", "botox", "lasik"))
    _req(db, t, p, kst(2026, 11, 10, 11), treatment="botox")
    db.commit()
    d = _get(client, t, f"inflow?{NOV}")
    assert d["buttons"] == [{"target": "call", "n": 3}, {"target": "homepage", "n": 1}]
    assert d["treatments"] == [{"treatment": "botox", "consults": 1, "views": 2}, {"treatment": "lasik", "consults": 0, "views": 1}]
    assert "buttons" not in d["suppressed"] and "treatments.views" not in d["suppressed"]


def test_buttons_hidden_under_30_views(client, db):
    t, p = _tenant(db), _patient(db)
    _events(db, t.hospital_id, 29, clicks=("call",), interests=("botox", "lasik"))
    _req(db, t, p, kst(2026, 11, 10, 11), treatment="botox")
    db.commit()
    d = _get(client, t, f"inflow?{NOV}")
    assert d["buttons"] is None
    assert d["treatments"] == [{"treatment": "botox", "consults": 1, "views": None}]  # 관심만 있는 항목도 숨김
    assert {"buttons", "treatments.views"} <= set(d["suppressed"])


def test_events_outside_period_or_other_hospital_not_counted(client, db):
    t, other = _tenant(db), _tenant(db, name="다른 병원", hospital_id=9002)
    _events(db, t.hospital_id, 30, clicks=("email",))
    _events(db, other.hospital_id, 40, clicks=("call", "call"), interests=("botox",))
    _events(db, t.hospital_id, 0, day=date(2026, 10, 31), clicks=("reserve",))  # 지난달
    d = _get(client, t, f"inflow?{NOV}")
    assert d["buttons"] == [{"target": "email", "n": 1}]
    assert d["treatments"] == []


def _question(db, r, at, original, translated=None):
    db.add(BookingQuestion(request_id=r.id, text_original=original, text_translated=translated,
                           created_at=at.astimezone(timezone.utc)))


def test_pre_visit_topics_counted_per_question_in_period(client, db):
    t, other, p = _tenant(db), _tenant(db, name="다른 병원", hospital_id=9002), _patient(db)
    r, r2 = _req(db, t, p, kst(2026, 11, 1, 10)), _req(db, other, p, kst(2026, 11, 1, 10))
    _question(db, r, kst(2026, 11, 5, 10), "通訳はいますか")
    _question(db, r, kst(2026, 11, 6, 10), "มีล่ามไหม", "통역 되나요?")
    _question(db, r, kst(2026, 11, 7, 10), "Is there parking and can I pay by card?")
    _question(db, r, kst(2026, 10, 20, 10), "多少钱")  # 기간 밖
    _question(db, r2, kst(2026, 11, 5, 10), "多少钱")  # 다른 병원
    db.commit()
    d = _get(client, t, f"inflow?{NOV}")
    assert d["preVisitTopics"] == [{"topic": "interpreter", "n": 2}, {"topic": "payment", "n": 1}, {"topic": "parking", "n": 1}]


def _rate(db, r, score, tags, at):
    db.add(Satisfaction(request_id=r.id, score=score, tags=tags, created_at=at.astimezone(timezone.utc)))


def test_satisfaction_avg_good_bad(client, db):
    t, other, p = _tenant(db), _tenant(db, name="다른 병원", hospital_id=9002), _patient(db)
    rs = [_req(db, t, p, kst(2026, 11, 1, 10 + i), status="visited") for i in range(4)]
    _rate(db, rs[0], 5, ["kind", "interpreter"], kst(2026, 11, 10, 10))
    _rate(db, rs[1], 4, ["kind"], kst(2026, 11, 11, 10))
    _rate(db, rs[2], 2, ["wait"], kst(2026, 11, 12, 10))
    _rate(db, rs[3], 1, ["price"], kst(2026, 10, 12, 10))  # 기간 밖
    _rate(db, _req(db, other, p, kst(2026, 11, 1, 10), status="visited"), 1, ["wait"], kst(2026, 11, 12, 10))  # 다른 병원
    db.commit()
    s = _get(client, t, f"aftercare?{NOV}")["satisfaction"]
    assert s == {"avg": 3.7, "n": 3, "good": [{"tag": "kind", "n": 2}, {"tag": "interpreter", "n": 1}],
                 "bad": [{"tag": "wait", "n": 1}]}


def test_satisfaction_hidden_under_3(client, db):
    t, p = _tenant(db), _patient(db)
    for i, (score, tags) in enumerate(((5, ["kind"]), (1, ["wait"]))):
        _rate(db, _req(db, t, p, kst(2026, 11, 1, 10 + i), status="visited"), score, tags, kst(2026, 11, 10 + i, 10))
    db.commit()
    d = _get(client, t, f"aftercare?{NOV}")
    assert d["satisfaction"] == {"avg": None, "n": 2, "good": [], "bad": []}  # 2명뿐이면 누가 뭘 골랐는지 짐작되지 않게 칩도 숨김
    assert "satisfaction" in d["suppressed"]


def test_satisfaction_is_whole_months_so_day_ranges_cannot_isolate_one_patient(client, db):
    """11/30 코드 검증: 11/1~4(3건)와 11/1~5(4건)를 비교하면 11/5에 낸 1명의 별점·칩이 그대로 나왔음.
    만족도는 기간이 걸친 달 전체로 묶어서, 하루 단위로 범위를 바꿔도 같은 값."""
    t, p = _tenant(db), _patient(db)
    for i, (score, tags) in enumerate(((5, ["kind"]), (5, ["kind"]), (4, ["explain"]), (2, ["wait", "price"]))):
        _rate(db, _req(db, t, p, kst(2026, 11, 1, 10 + i), status="visited"), score, tags, kst(2026, 11, 1 + i if i < 3 else 5, 10))
    db.commit()
    a = _get(client, t, "aftercare?from=2026-11-01&to=2026-11-04")["satisfaction"]
    b = _get(client, t, "aftercare?from=2026-11-01&to=2026-11-05")["satisfaction"]
    one_day = _get(client, t, "aftercare?from=2026-11-05&to=2026-11-05")["satisfaction"]
    assert a == b == one_day and a["n"] == 4
