"""수기 예약 서버 저장 (11/30 B·C 묶음). 전화·방문 접수처럼 병원이 직접 넣는 예약 — 병원별, 다른 직원·기기에서도 보임."""

import pytest
from sqlalchemy.orm import Session

from test_booking_tenant import _staff_headers, _tenant

URL = "/api/v1/tenant/manual-bookings"
ONE = {"slot": "2026-12-03T01:30:00Z", "name": "W.L.", "treatment": "피코 토닝", "memo": "전화 접수", "status": "confirmed"}


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


def test_crud(client, db):
    h = _staff_headers(_tenant(db))
    made = client.post(URL, json=ONE, headers=h)
    assert made.status_code == 201, made.json()
    m = made.json()
    assert {k: m[k] for k in ("name", "treatment", "memo", "status")} == {k: ONE[k] for k in ("name", "treatment", "memo", "status")}
    assert m["slot"].startswith("2026-12-03T01:30")
    got = client.get(URL, headers=h).json()
    assert [x["id"] for x in got] == [m["id"]]
    up = client.patch(f"{URL}/{m['id']}", json={"status": "visited", "memo": "방문함"}, headers=h)
    assert up.status_code == 200 and up.json()["status"] == "visited" and up.json()["memo"] == "방문함"
    assert up.json()["name"] == "W.L."  # 안 보낸 칸은 그대로
    assert client.delete(f"{URL}/{m['id']}", headers=h).status_code == 204
    assert client.get(URL, headers=h).json() == []


def test_range_filter_by_kst_day(client, db):
    h = _staff_headers(_tenant(db))
    # 12/2 23:30 KST = 12/2 14:30Z, 12/3 00:30 KST = 12/2 15:30Z
    for slot in ("2026-12-02T14:30:00Z", "2026-12-02T15:30:00Z", "2026-12-04T01:00:00Z"):
        client.post(URL, json={**ONE, "slot": slot}, headers=h)
    day3 = client.get(URL, params={"from": "2026-12-03", "to": "2026-12-03"}, headers=h).json()
    assert [x["slot"][:16] for x in day3] == ["2026-12-02T15:30"]
    assert len(client.get(URL, params={"from": "2026-12-02", "to": "2026-12-04"}, headers=h).json()) == 3
    all_ = client.get(URL, headers=h).json()
    assert [x["slot"][:16] for x in all_] == ["2026-12-02T14:30", "2026-12-02T15:30", "2026-12-04T01:00"]  # 시각 순


def test_other_tenant_404(client, db):
    mine, other = _tenant(db), _tenant(db, name="다른 병원", hospital_id=9002)
    m = client.post(URL, json=ONE, headers=_staff_headers(mine)).json()
    oh = _staff_headers(other)
    assert client.get(URL, headers=oh).json() == []
    assert client.patch(f"{URL}/{m['id']}", json={"status": "visited"}, headers=oh).status_code == 404
    assert client.delete(f"{URL}/{m['id']}", headers=oh).status_code == 404


def test_status_must_be_known(client, db):
    h = _staff_headers(_tenant(db))
    assert client.post(URL, json={**ONE, "status": "paid"}, headers=h).status_code == 422
    m = client.post(URL, json=ONE, headers=h).json()
    assert client.patch(f"{URL}/{m['id']}", json={"status": "pending"}, headers=h).status_code == 422


def test_name_and_slot_required(client, db):
    h = _staff_headers(_tenant(db))
    for bad in ({**ONE, "name": ""}, {**ONE, "name": " "}, {k: v for k, v in ONE.items() if k != "slot"},
                {**ONE, "slot": "2026-12-03T10:30"}, {**ONE, "memo": "x" * 501}):
        assert client.post(URL, json=bad, headers=h).status_code == 422, bad


def test_requires_staff_token(client, db):
    _tenant(db)
    assert client.get(URL).status_code == 401
    assert client.post(URL, json=ONE).status_code == 401
