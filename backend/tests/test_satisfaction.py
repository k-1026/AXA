"""방문 뒤 만족도 (11/30 B·C 묶음): 별점(1~5, 필수) + 선택형 칩(건너뛰어도 됨), 요청서당 1번, 병원 내부용 —
환자 응답에는 '냈는지'만 (점수는 돌려주지 않음, compliance: 후기·만족도 공개 X)."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.booking.models import BookingRequest
from modules.satisfaction.models import Satisfaction
from test_booking_patient import make_hospital, patient, post, slot


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


def _booking(client, db, h, me, status="visited", days=3) -> str:
    rid = post(client, h, me, preferred_slots=[slot(days)]).json()["id"]
    r = db.get(BookingRequest, uuid.UUID(rid))
    r.status = status
    db.commit()
    return rid


def _rate(client, me, rid, **body):
    return client.post(f"/api/v1/me/booking-requests/{rid}/satisfaction", json=body, headers=me)


def test_visited_or_paid_once(client, db):
    h, me = make_hospital(db), patient(client)
    for status, days in (("visited", 3), ("paid", 4)):
        rid = _booking(client, db, h, me, status, days)
        r = _rate(client, me, rid, score=5, tags=["kind", "interpreter"])
        assert r.status_code == 201, r.json()
        assert r.json()["satisfaction_done"] is True
        again = _rate(client, me, rid, score=1)
        assert (again.status_code, again.json()["code"]) == (409, "satisfaction.exists")
    row = db.scalar(select(Satisfaction).limit(1))
    assert row.score == 5 and row.tags == ["kind", "interpreter"]


def test_not_visited_409(client, db):
    h, me = make_hospital(db), patient(client)
    for i, status in enumerate(("pending", "confirmed", "cancelled", "no_show")):
        rid = _booking(client, db, h, me, status, days=3 + i)
        r = _rate(client, me, rid, score=4)
        assert (r.status_code, r.json()["code"]) == (409, "booking.invalid_transition"), status


def test_other_patient_404(client, db):
    h = make_hospital(db)
    me, other = patient(client), patient(client, email="other@example.com")
    rid = _booking(client, db, h, me)
    assert _rate(client, other, rid, score=5).status_code == 404
    assert _rate(client, me, str(uuid.uuid4()), score=5).status_code == 404


def test_score_and_tags_validated(client, db):
    h, me = make_hospital(db), patient(client)
    rid = _booking(client, db, h, me)
    for bad in ({"score": 0}, {"score": 6}, {}, {"score": 4, "tags": ["great"]}, {"score": 4, "tags": ["kind"] * 8}):
        assert _rate(client, me, rid, **bad).status_code == 422, bad
    assert db.scalar(select(Satisfaction)) is None


def test_stars_only_ok_and_duplicate_tags_once(client, db):
    h, me = make_hospital(db), patient(client)
    a, b = _booking(client, db, h, me, days=3), _booking(client, db, h, me, days=4)
    assert _rate(client, me, a, score=3).status_code == 201
    assert _rate(client, me, b, score=2, tags=["wait", "wait", "price"]).status_code == 201
    rows = {str(s.request_id): s.tags for s in db.scalars(select(Satisfaction))}
    assert rows == {a: [], b: ["wait", "price"]}


def test_me_shows_done_flag_not_score(client, db):
    h, me = make_hospital(db), patient(client)
    rated, not_rated = _booking(client, db, h, me, days=3), _booking(client, db, h, me, days=4)
    _rate(client, me, rated, score=5, tags=["kind"])
    mine = {x["id"]: x for x in client.get("/api/v1/me/booking-requests", headers=me).json()}
    assert mine[rated]["satisfaction_done"] is True and mine[not_rated]["satisfaction_done"] is False
    assert not any(k in mine[rated] for k in ("score", "satisfaction", "satisfaction_score", "tags"))
    detail = client.get(f"/api/v1/me/booking-requests/{rated}", headers=me).json()
    assert detail["satisfaction_done"] is True and "score" not in detail


def test_schema_tags_match_model_codes():
    from typing import get_args

    from modules.booking.schemas_patient import SatTag
    from modules.satisfaction.models import SAT_TAGS

    assert get_args(SatTag) == SAT_TAGS
