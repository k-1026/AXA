"""11/30 코드 검증: 잘못된 일시·날짜가 500(internal)으로 떨어지던 것 → 422 validation.

- 시간대 없는 일시(2026-12-03T10:00:00)는 저장·비교할 때 ValueError (UTCDateTime) → 500이었음
- 아주 이르거나 늦은 날짜(0001-01-02, 9999-12-31)는 한국 시간 → UTC 바꿀 때 OverflowError → 500이었음
"""

import pytest
from sqlalchemy.orm import Session

from modules.booking import service
from test_admin import H, admin_env, admin_token  # noqa: F401 — admin_env는 관리자 계정 설정 fixture
from test_booking_tenant import _data, _patient, _staff_headers, _tenant

API = "/api/v1"


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


def _is_422(r):
    assert r.status_code == 422 and r.json()["code"] == "validation", r.text


def test_naive_datetime_is_422_not_500(client, db):
    p, t = _patient(db), _tenant(db)
    req = service.create_request(db, p.id, t.id, _data())
    h = _staff_headers(t)
    _is_422(client.post(f"{API}/tenant/booking-requests/{req.id}/confirm", json={"slot": "2026-11-21T01:00:00"}, headers=h))
    _is_422(client.post(f"{API}/tenant/booking-requests/{req.id}/propose", json={"slot": "2026-11-21T05:00:00"}, headers=h))
    _is_422(client.get(f"{API}/tenant/booking-requests?from=2026-11-01T00:00:00", headers=h))
    _is_422(client.get(f"{API}/tenant/booking-requests?to=2026-11-30T00:00:00", headers=h))


@pytest.mark.parametrize("path", [
    "analytics/summary?from=0001-01-02&to=0001-01-05",
    "analytics/booking?from=9999-12-30&to=9999-12-31",
    "analytics/inflow?from=0001-01-01&to=0001-01-01",
    "analytics/aftercare?from=9999-12-01&to=9999-12-31",
    "analytics/series?from=0001-01-01&to=0001-01-07",
    "manual-bookings?to=9999-12-31",
    "manual-bookings?from=0001-01-01",
])
def test_extreme_dates_are_422_not_500(client, db, path):
    _is_422(client.get(f"{API}/tenant/{path}", headers=_staff_headers(_tenant(db))))


def test_admin_extreme_month_is_422_not_500(client, db, admin_env):
    tok = admin_token(client)
    for month in ("9999-12", "0001-01"):
        _is_422(client.get(f"{API}/admin/tenants?month={month}", headers=H(tok)))
