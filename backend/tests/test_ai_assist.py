"""병원 쪽 AI (12/1, agent 모듈 A 작성): 상담 답장 초안 · 사후관리 대화 요약. 실제 LLM은 부르지 않음, 가상 데이터만.

- 둘 다 요청서 번역(해외 LLM) 동의가 있을 때만 LLM을 부름 (번역과 같은 규칙, 결정 25)
- 답장 초안은 저장하지 않음 → 직원이 고쳐 보내면 그때 `ai_draft=True`로 저장 (AGENTS.md 6절)
"""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from db_rows import demo_staff
from modules.aftercare import service as aftercare
from modules.agent import translate
from modules.audit.models import AuditLog
from modules.booking.models import Reply
from modules.consent.models import Consent

from test_aftercare_tenant import _h, _patient, _req, _tenant
from test_translate import _consent

DRAFT = "안녕하세요. 상담 요청 잘 받았습니다. 희망하신 시간은 확인 후 안내드리겠습니다."


class FakeLLM:
    def __init__(self, text: str = DRAFT, fail: bool = False):
        self.text, self.fail, self.calls = text, fail, []

    def chat(self, messages, **kw):
        self.calls.append({"messages": messages, **kw})
        if self.fail:
            raise RuntimeError("down")
        from ai.llm.client import LLMResponse

        return LLMResponse(text=self.text, tool_calls=[], provider="fake", model="fake")


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


def _use(monkeypatch, llm):
    monkeypatch.setattr(translate, "_llm", lambda: llm)
    return llm


def _audits(db, action):
    return list(db.scalars(select(AuditLog).where(AuditLog.action == action)))


# ------------------------------------------------------------------ 답장 초안
def test_reply_draft_returns_text_and_saves_nothing(client, db, monkeypatch):
    p, t = _patient(db), _tenant(db)
    r = _req(db, p, t, visited=False)
    r.message_original = "可以用英文溝通嗎？ 我的電話 0912-345-678"
    r.health_info = "아토피 있음"  # 건강정보는 LLM에 보내지 않음
    db.commit()
    _consent(db, p, r)
    llm = _use(monkeypatch, FakeLLM())

    res = client.post(f"/api/v1/tenant/booking-requests/{r.id}/reply-draft", headers=_h(t))
    assert res.status_code == 200, res.text
    assert res.json() == {"text": DRAFT, "ai_draft": True}
    assert db.scalars(select(Reply)).all() == []  # 초안은 저장하지 않음
    assert len(_audits(db, "booking.draft")) == 1  # 환자 글을 읽어 LLM에 보냄 → 열람 기록

    user = llm.calls[0]["messages"][-1]["content"]
    assert llm.calls[0]["service"] == "draft_reply"
    assert all(x in user for x in ("병원: 가상 병원 9001", "피부과", "레이저 토닝", "확인 대기", "可以用英文溝通嗎"))
    assert "0912-345-678" not in user and "아토피" not in user


def test_reply_draft_needs_translation_consent(client, db, monkeypatch):
    p, t = _patient(db), _tenant(db)
    r = _req(db, p, t, visited=False)
    llm = _use(monkeypatch, FakeLLM())
    res = client.post(f"/api/v1/tenant/booking-requests/{r.id}/reply-draft", headers=_h(t))
    assert res.status_code == 422 and res.json()["code"] == "consent.required"
    assert res.json()["detail"]["missing"] == ["overseas_transfer"]
    assert llm.calls == []


def test_reply_draft_other_hospital_is_not_found(client, db, monkeypatch):
    p, t, other = _patient(db), _tenant(db), _tenant(db, 9002)
    r = _req(db, p, t, visited=False)
    _consent(db, p, r)
    llm = _use(monkeypatch, FakeLLM())
    res = client.post(f"/api/v1/tenant/booking-requests/{r.id}/reply-draft", headers=_h(other))
    assert res.status_code == 404 and llm.calls == []


def test_reply_draft_llm_failure_is_503(client, db, monkeypatch):
    p, t = _patient(db), _tenant(db)
    r = _req(db, p, t, visited=False)
    _consent(db, p, r)
    _use(monkeypatch, FakeLLM(fail=True))
    res = client.post(f"/api/v1/tenant/booking-requests/{r.id}/reply-draft", headers=_h(t))
    assert res.status_code == 503 and res.json()["code"] == "agent.unavailable"


def test_sent_reply_keeps_ai_draft_mark(client, db):
    p, t = _patient(db), _tenant(db)
    r = _req(db, p, t, visited=False)
    staff = demo_staff(db, t.id)
    res = client.post(f"/api/v1/tenant/booking-requests/{r.id}/replies", json={"text": DRAFT, "ai_draft": True},
                      headers=_h(t, str(staff.id)))
    assert res.status_code == 201 and res.json()["ai_draft"] is True
    res = client.post(f"/api/v1/tenant/booking-requests/{r.id}/replies", json={"text": "직접 쓴 답장"}, headers=_h(t, str(staff.id)))
    assert res.json()["ai_draft"] is False
    rows = {x.text_ko: x for x in db.scalars(select(Reply))}
    assert rows[DRAFT].ai_draft is True and rows[DRAFT].approved_by == staff.id  # 직원이 보내기 = 승인


# ------------------------------------------------------------------ 사후관리 요약
def _thread(db, t, p, r, *texts):
    thread = aftercare.patient_open(db, p.id, r.id, texts[0])
    staff = demo_staff(db, t.id)
    for i, text in enumerate(texts[1:]):
        if i % 2 == 0:
            aftercare.tenant_reply(db, t.id, str(staff.id), thread.id, text)
        else:
            aftercare.patient_open(db, p.id, r.id, text)
    return thread


def test_aftercare_summary_saves_summary_and_adds_keywords(client, db, monkeypatch):
    p, t = _patient(db), _tenant(db)
    r = _req(db, p, t)
    _consent(db, p, r)
    thread = _thread(db, t, p, r, "還是有點紅，正常嗎？", "사진을 보내 주세요")
    aftercare.tenant_update(db, t.id, thread.id, None, ["붓기"])  # 직원이 붙인 태그는 앞에 그대로
    llm = _use(monkeypatch, FakeLLM('{"summary": "레이저 토닝 뒤 붉은기 문의", "keywords": ["붉은기", "붓기"]}'))

    res = client.post(f"/api/v1/tenant/aftercare/{thread.id}/summary", headers=_h(t))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["summary"] == "레이저 토닝 뒤 붉은기 문의" and body["tags"] == ["붓기", "붉은기"]
    assert [m["text_original"] for m in body["messages"]] == ["還是有點紅，正常嗎？", "사진을 보내 주세요"]
    db.refresh(thread)
    assert thread.summary == "레이저 토닝 뒤 붉은기 문의" and thread.tags == ["붓기", "붉은기"]
    assert len(_audits(db, "aftercare.summary")) == 1
    user = llm.calls[0]["messages"][-1]["content"]
    assert llm.calls[0]["service"] == "aftercare_summary"
    assert "환자: 還是有點紅" in user and "병원: 사진을 보내 주세요" in user


def test_aftercare_summary_needs_consent_and_own_hospital(client, db, monkeypatch):
    p, t, other = _patient(db), _tenant(db), _tenant(db, 9002)
    r = _req(db, p, t)
    thread = _thread(db, t, p, r, "還是有點紅")
    llm = _use(monkeypatch, FakeLLM('{"summary": "x", "keywords": []}'))
    res = client.post(f"/api/v1/tenant/aftercare/{thread.id}/summary", headers=_h(t))
    assert res.status_code == 422 and res.json()["code"] == "consent.required"
    _consent(db, p, r)
    assert client.post(f"/api/v1/tenant/aftercare/{thread.id}/summary", headers=_h(other)).status_code == 404
    assert llm.calls == []


def test_aftercare_summary_llm_failure_is_503_and_keeps_old_values(client, db, monkeypatch):
    p, t = _patient(db), _tenant(db)
    r = _req(db, p, t)
    _consent(db, p, r)
    thread = _thread(db, t, p, r, "still swollen")
    thread.summary = "이전 요약"
    db.commit()
    _use(monkeypatch, FakeLLM("JSON이 아닌 답"))
    res = client.post(f"/api/v1/tenant/aftercare/{thread.id}/summary", headers=_h(t))
    assert res.status_code == 503 and res.json()["code"] == "agent.unavailable"
    db.refresh(thread)
    assert thread.summary == "이전 요약"


def test_aftercare_summary_with_only_photos_is_validation(client, db, monkeypatch):
    p, t = _patient(db), _tenant(db)
    r = _req(db, p, t)
    _consent(db, p, r)
    thread = _thread(db, t, p, r, "📷")
    llm = _use(monkeypatch, FakeLLM())
    res = client.post(f"/api/v1/tenant/aftercare/{thread.id}/summary", headers=_h(t))
    assert res.status_code == 422 and res.json()["code"] == "validation" and llm.calls == []


def test_patient_token_cannot_use_ai_assist(client, db):
    from core.security import create_access_token

    tok = {"Authorization": "Bearer " + create_access_token(str(uuid.uuid4()), "patient", session_id="s")}
    assert client.post(f"/api/v1/tenant/booking-requests/{uuid.uuid4()}/reply-draft", headers=tok).status_code in (401, 403)
    assert client.post(f"/api/v1/tenant/aftercare/{uuid.uuid4()}/summary", headers=tok).status_code in (401, 403)
