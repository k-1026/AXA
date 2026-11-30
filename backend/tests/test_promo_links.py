"""병원 홍보 링크 저장 (11/30 B·C 묶음 — 이번엔 저장만: 만들기·목록·끄기, 방문 연결은 추후)."""

import re

import pytest
from sqlalchemy.orm import Session

from test_booking_tenant import _staff_headers, _tenant

URL = "/api/v1/tenant/promo-links"


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


def test_create_list_disable(client, db):
    t = _tenant(db)
    h = _staff_headers(t)
    a = client.post(URL, json={"name": "인스타그램"}, headers=h)
    b = client.post(URL, json={"name": "블로그"}, headers=h)
    assert a.status_code == b.status_code == 201
    assert a.json()["name"] == "인스타그램" and a.json()["disabled_at"] is None
    listed = client.get(URL, headers=h).json()
    assert [x["name"] for x in listed] == ["블로그", "인스타그램"]  # 최근 순
    off = client.post(f"{URL}/{a.json()['id']}/disable", headers=h)
    assert off.status_code == 200 and off.json()["disabled_at"] is not None
    assert {x["name"]: x["disabled_at"] is not None for x in client.get(URL, headers=h).json()} == {"블로그": False, "인스타그램": True}


def test_code_is_8_lowercase_alnum_and_unique(client, db):
    h = _staff_headers(_tenant(db))
    codes = [client.post(URL, json={"name": f"링크 {i}"}, headers=h).json()["code"] for i in range(10)]
    assert all(re.fullmatch(r"[a-z0-9]{8}", c) for c in codes)
    assert len(set(codes)) == 10


def test_other_tenant_cannot_see_or_disable(client, db):
    mine, other = _tenant(db), _tenant(db, name="다른 병원", hospital_id=9002)
    link = client.post(URL, json={"name": "인스타그램"}, headers=_staff_headers(mine)).json()
    assert client.get(URL, headers=_staff_headers(other)).json() == []
    assert client.post(f"{URL}/{link['id']}/disable", headers=_staff_headers(other)).status_code == 404


def test_active_limit_20(client, db):
    h = _staff_headers(_tenant(db))
    ids = [client.post(URL, json={"name": f"링크 {i}"}, headers=h).json()["id"] for i in range(20)]
    over = client.post(URL, json={"name": "21번째"}, headers=h)
    assert (over.status_code, over.json()["code"]) == (409, "promo.limit")
    client.post(f"{URL}/{ids[0]}/disable", headers=h)
    assert client.post(URL, json={"name": "21번째"}, headers=h).status_code == 201


def test_requires_staff_token(client, db):
    _tenant(db)
    assert client.get(URL).status_code == 401
    assert client.post(URL, json={"name": "x"}).status_code == 401


def test_name_required_and_max_30(client, db):
    h = _staff_headers(_tenant(db))
    for bad in ({}, {"name": ""}, {"name": "  "}, {"name": "가" * 31}):
        assert client.post(URL, json=bad, headers=h).status_code == 422, bad
