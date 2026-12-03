"""LLM 호출이 붙은 기능의 횟수 상한 (12/3, OWASP LLM10 무제한 소비).

- 요청서 보내기: 저장된 내 요청서 수 (시간·일)
- 사후관리 글 보내기: 저장된 내 글 수 (분·일)
- 직원 AI 초안·요약: 병원(tenant)당 분 상한 (메모리)
- 가입: 같은 IP에서 시간 상한 (메모리)
"""

import pytest
from sqlalchemy.orm import Session

from modules.aftercare import router_patient as aftercare_router
from modules.agent import assist
from modules.booking import router_patient as booking_router
from test_aftercare_patient import _me, _req, _tenant, _url
from test_ai_assist import FakeLLM, _use
from test_aftercare_tenant import _h, _patient
from test_aftercare_tenant import _req as _staff_req
from test_aftercare_tenant import _tenant as _staff_tenant
from test_booking_patient import SIGNUP as SIGNUP_BODY
from test_booking_patient import make_hospital, patient, post, slot
from test_translate import _consent


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


def test_booking_create_limit(client, db, monkeypatch):
    from datetime import timedelta

    monkeypatch.setattr(booking_router, "CREATE_LIMITS", ((timedelta(hours=1), 1, "hour"),))
    h, me = make_hospital(db), patient(client)
    assert post(client, h, me, preferred_slots=[slot(3)]).status_code == 201
    r = post(client, h, me, preferred_slots=[slot(5)])
    assert r.status_code == 429 and r.json()["code"] == "rate_limited" and r.json()["detail"]["limit"] == "hour"


def test_aftercare_send_limit(client, db, monkeypatch):
    from datetime import timedelta

    monkeypatch.setattr(aftercare_router, "SEND_LIMITS", ((timedelta(minutes=1), 2, "minute"),))
    (p, me), t = _me(client, db), _tenant(db)
    r = _req(db, p, t)
    for text in ("one", "two"):
        assert client.post(_url(r) + "/messages", json={"text": text}, headers=me).status_code == 201
    res = client.post(_url(r) + "/messages", json={"text": "three"}, headers=me)
    assert res.status_code == 429 and res.json()["detail"]["limit"] == "minute"


def test_reply_draft_limit_per_hospital(client, db, monkeypatch):
    monkeypatch.setattr(assist, "ASSIST_PER_MINUTE", 1)
    p, t = _patient(db), _staff_tenant(db)
    r = _staff_req(db, p, t, visited=False)
    _consent(db, p, r)
    _use(monkeypatch, FakeLLM())
    url = f"/api/v1/tenant/booking-requests/{r.id}/reply-draft"
    assert client.post(url, headers=_h(t)).status_code == 200
    res = client.post(url, headers=_h(t))
    assert res.status_code == 429 and res.json()["code"] == "rate_limited"


def test_signup_limit_per_ip(client, monkeypatch):
    from modules.auth import attempts

    monkeypatch.setattr(attempts.by_signup_ip, "max_failures", 2)
    for i in range(2):
        r = client.post("/api/v1/auth/patient/signup", json={**SIGNUP_BODY, "email": f"limit{i}@example.com"})
        assert r.status_code == 201, r.json()
    r = client.post("/api/v1/auth/patient/signup", json={**SIGNUP_BODY, "email": "limit9@example.com"})
    assert r.status_code == 429 and r.json()["code"] == "auth.too_many_attempts"
