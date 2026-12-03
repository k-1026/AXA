"""챗봇 API (7b): POST /chatbot/ask, DELETE /chatbot/sessions/{id}. 가짜 LLM, 메모리 SQLite, 가상 값만."""

import json
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from ai.agent.service import DRAFT_KEPT_KEYS, RateLimiter
from ai.llm.client import LLMResponse, ToolCall
from ai.llm.retry import AllProvidersFailed
from modules.chatbot import service as chat_service
from modules.chatbot.models import ChatMessage, ChatSession
from modules.chatbot.store import DbSessionStore

from db_rows import demo_partner
from test_auth_patient import auth, signup, withdraw
from test_hospitals import files, hosp, load  # noqa: F401 — files는 fixture

ASK = "/api/v1/chatbot/ask"


class ScriptLLM:
    def __init__(self, script):
        self.script, self.calls = list(script), []

    def chat(self, messages, *, tools=None, service="chatbot", **kw):
        self.calls.append(messages)
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def say(text):
    return LLMResponse(text=text, tool_calls=[], provider="fake", model="fake")


def call(name, args, cid="c1"):
    return LLMResponse(text=None, tool_calls=[ToolCall(id=cid, name=name, arguments=args)], provider="fake", model="fake")


@pytest.fixture
def llm(client):
    from main import app

    fake = ScriptLLM([])
    app.dependency_overrides[chat_service.get_llm] = lambda: fake
    app.dependency_overrides[chat_service.get_limiter] = lambda: RateLimiter(per_minute=1000, per_day=10000)
    yield fake
    app.dependency_overrides.clear()


def db(engine) -> Session:
    return Session(engine, expire_on_commit=False)


def ask(client, token, message, session_id=None, language=None):
    body = {"message": message, "session_id": session_id}
    if language:
        body["language"] = language
    return client.post(ASK, headers=auth(token), json=body)


# ------------------------------------------------------------------ 로그인·입력
def test_login_required(client, llm):
    r = client.post(ASK, json={"message": "hi"})
    assert r.status_code == 401 and r.json()["code"] == "auth.required"
    assert client.delete(f"/api/v1/chatbot/sessions/{uuid.uuid4()}").status_code == 401


def test_input_validation(client, llm):
    token = signup(client)
    assert ask(client, token, "").json()["code"] == "validation"
    assert ask(client, token, "x" * 1001).json()["code"] == "validation"
    r = ask(client, token, "hi", language="th")
    assert r.status_code == 422 and r.json()["code"] == "validation" and r.json()["detail"]["language"] == "th"
    assert llm.calls == []


# ------------------------------------------------------------------ 대화와 저장
def test_first_ask_creates_db_session_with_masked_text_only(client, llm, db_engine):
    token = signup(client)
    llm.script = [say("Hello!")]
    r = ask(client, token, "Hi, my email is kim.test@example.com")
    assert r.status_code == 200, r.json()
    body = r.json()
    assert body["text"] == "Hello!" and body["cards"] == [] and body["ai_generated"] is True and body["blocked"] is False
    with db(db_engine) as s:
        sess = s.get(ChatSession, uuid.UUID(body["session_id"]))
        assert sess.title == "Hi, my email is [email]"
        assert sess.lang == "zh-TW"  # 언어를 안 보내면 계정 선호 언어
        msgs = s.scalars(select(ChatMessage).order_by(ChatMessage.id)).all()
        assert [(m.role, m.content) for m in msgs] == [("user", "Hi, my email is [email]"), ("assistant", "Hello!")]


def test_unsupported_language_message_gets_english_notice_and_is_saved(client, llm, db_engine):
    # 태국어로 쓰면 LLM 없이 영어 안내 (11/30 결정 41). API 응답·대화 저장까지
    from ai.agent.core.orchestrator import UNSUPPORTED_LANGUAGE_REPLY

    token = signup(client)
    r = ask(client, token, "อยากจองคลินิกผิวหนังพรุ่งนี้", language="ko")
    assert r.status_code == 200, r.json()
    body = r.json()
    assert body["text"] == UNSUPPORTED_LANGUAGE_REPLY and body["ai_generated"] is False and body["blocked"] is False
    assert llm.calls == []
    with db(db_engine) as s:
        msgs = s.scalars(select(ChatMessage).order_by(ChatMessage.id)).all()
        assert [m.role for m in msgs] == ["user", "assistant"] and msgs[1].content == UNSUPPORTED_LANGUAGE_REPLY


def test_follow_up_reads_history_from_db_and_restores_shown_hospitals(client, llm, db_engine, files):
    # 챗봇 병원 찾기는 실제 병원 DB를 읽음 (modules/chatbot/hospitals.py) → 가상 값으로 2곳 적재
    load(db_engine, **files(
        [hosp("Y1", "테스트피부과A", sgguCdNm="대구수성구"), hosp("Y2", "테스트피부과B", sgguCdNm="대구수성구")],
        registered=[{"registration_no": "M-1", "ykiho": "Y1"}, {"registration_no": "M-2", "ykiho": "Y2"}],
        hours=[{"ykiho": "Y1", "has_dermatology": "Y"}, {"ykiho": "Y2", "has_dermatology": "Y"}],
    ))
    token = signup(client)
    llm.script = [
        call("search_hospitals", {"department": "피부과", "district": "수성구", "language": "en"}),
        say("Two clinics found."),
        say("OK, the first one."),
    ]
    sid = ask(client, token, "acne scar clinics in Suseong-gu", language="en").json()["session_id"]
    with db(db_engine) as s:
        shown = s.get(ChatSession, uuid.UUID(sid)).state["shown_hospitals"]
        assert shown and set(shown[0]) == {"id", "name"}
        assert "Two clinics" in s.scalars(select(ChatMessage.content)).all()[-1]  # 도구 결과는 저장 X, 텍스트만
    r = ask(client, token, "the first one please", session_id=sid, language="en")
    assert r.status_code == 200
    last = llm.calls[-1]
    assert [m["content"] for m in last if m["role"] in ("user", "assistant")][:2] == [
        "acne scar clinics in Suseong-gu", "Two clinics found."]
    assert f"id {shown[0]['id']}" in last[0]["content"]  # "방금 보여 준 병원"이 시스템 맥락으로 복원됨


def test_draft_saved_without_health_info_or_inquiry(client, llm, db_engine):
    token = signup(client)
    me = client.get("/api/v1/me", headers=auth(token)).json()
    with db(db_engine) as s:
        demo_partner(s, 9002)  # 예약은 메디대구 입점 가상 병원만 (결정 31)
        sid = DbSessionStore(s).create(me["id"], "en", "t", {"residency": "short_term"}).id
        s.commit()  # create는 commit하지 않음 (첫 append와 한 번에)
    secret = "scars on both cheeks since 2024"
    llm.script = [
        call("prepare_booking_request", {"hospital_id": 9002, "preferred_slots": ["2026-12-04 10:00"], "language": "en",
                                         "inquiry": "scar laser options", "nationality": "TW", "visa_needed": False,
                                         "visa_statement": "no visa help", "health_info": secret}),
        say("Check the card."),
    ]
    r = ask(client, token, "book clinic B, no visa help", session_id=sid, language="en")
    assert r.status_code == 200, r.json()
    card = next(c for c in r.json()["cards"] if c["type"] == "booking_draft")["data"]
    assert card["request"]["health_info"] == secret  # 제출용 값은 화면 카드로만 나감
    with db(db_engine) as s:
        state = s.get(ChatSession, uuid.UUID(sid)).state
    dumped = json.dumps(state, ensure_ascii=False)
    assert secret not in dumped and "scar laser" not in dumped
    assert set(state["draft"]) <= set(DRAFT_KEPT_KEYS)


# ------------------------------------------------------------------ 격리·삭제
def test_other_patient_cannot_continue_or_delete_my_session(client, llm, db_engine):
    mine = signup(client)
    other = signup(client, email="patient2@example.com")
    llm.script = [say("Hello!")]
    sid = ask(client, mine, "hi").json()["session_id"]

    r = ask(client, other, "show me", session_id=sid)
    assert r.status_code == 404 and r.json()["code"] == "not_found"
    r = client.delete(f"/api/v1/chatbot/sessions/{sid}", headers=auth(other))
    assert r.status_code == 404 and r.json()["code"] == "not_found"
    with db(db_engine) as s:
        assert s.get(ChatSession, uuid.UUID(sid)) is not None
    assert len(llm.calls) == 1  # 남의 세션 요청은 LLM까지 가지 않음


def test_delete_my_session_then_it_is_gone(client, llm, db_engine):
    token = signup(client)
    llm.script = [say("Hello!")]
    sid = ask(client, token, "hi").json()["session_id"]
    assert client.delete(f"/api/v1/chatbot/sessions/{sid}", headers=auth(token)).status_code == 204
    with db(db_engine) as s:
        assert s.get(ChatSession, uuid.UUID(sid)) is None
        assert s.scalars(select(ChatMessage)).all() == []
    assert ask(client, token, "again", session_id=sid).status_code == 404
    assert client.delete(f"/api/v1/chatbot/sessions/{sid}", headers=auth(token)).status_code == 404
    assert client.delete("/api/v1/chatbot/sessions/not-a-uuid", headers=auth(token)).status_code == 404


def test_withdraw_deletes_chat_sessions(client, llm, db_engine):
    token = signup(client)
    llm.script = [say("Hello!")]
    ask(client, token, "hi")
    assert withdraw(client, token).status_code == 204
    with db(db_engine) as s:
        assert s.scalars(select(ChatSession)).all() == [] and s.scalars(select(ChatMessage)).all() == []


# ------------------------------------------------------------------ 제한·장애
def test_rate_limited(client, llm):
    from main import app

    tight = RateLimiter(per_minute=1, per_day=10)
    app.dependency_overrides[chat_service.get_limiter] = lambda: tight
    token = signup(client)
    llm.script = [say("one"), say("two")]
    assert ask(client, token, "hi").status_code == 200
    r = ask(client, token, "hi again")
    assert r.status_code == 429 and r.json()["code"] == "rate_limited" and r.json()["detail"]["limit"] == "minute"


def test_rate_limit_holds_across_instances(client, llm):
    """요청마다 메모리 제한이 새로 생겨도(서버리스 인스턴스가 바뀌는 경우) DB에 저장된 질문 수로 막힌다 (12/3)."""
    from main import app

    app.dependency_overrides[chat_service.get_limiter] = lambda: RateLimiter(per_minute=2, per_day=10)
    token = signup(client)
    llm.script = [say("one"), say("two"), say("three")]
    assert ask(client, token, "hi").status_code == 200
    assert ask(client, token, "hi again").status_code == 200
    r = ask(client, token, "third")
    assert r.status_code == 429 and r.json()["detail"]["limit"] == "minute" and r.json()["detail"]["retry_after"] >= 1


def test_all_llm_providers_failing_returns_503_without_saving(client, llm, db_engine):
    token = signup(client)
    llm.script = [AllProvidersFailed([])]
    r = ask(client, token, "hi")
    assert r.status_code == 503 and r.json()["code"] == "chatbot.unavailable"
    with db(db_engine) as s:
        assert s.scalars(select(ChatSession)).all() == []


# ------------------------------------------------------------------ 7e: 지난 대화
def test_new_session_and_first_messages_are_one_transaction(client, llm, db_engine):
    """새 대화: 세션 만들기와 첫 메시지 저장이 한 번에 → 메시지 저장이 실패하면 빈 세션도 남지 않음."""
    from sqlalchemy.exc import IntegrityError

    from ai.agent.session_store import StoredMessage

    token = signup(client)
    me = client.get("/api/v1/me", headers=auth(token)).json()
    with db(db_engine) as s:
        store = DbSessionStore(s)
        sid = store.create(me["id"], "en", "t", {}).id
        with pytest.raises(IntegrityError):
            store.append(sid, [StoredMessage("system", "x")], {})  # role 제약 위반 → 저장 실패
        s.rollback()
    with db(db_engine) as s:
        assert s.scalars(select(ChatSession)).all() == []

    llm.script = [say("hello")]
    assert ask(client, token, "hi").status_code == 200
    with db(db_engine) as s:
        assert len(s.scalars(select(ChatSession)).all()) == 1
        assert len(s.scalars(select(ChatMessage)).all()) == 2


def test_list_and_read_my_sessions_text_only(client, llm):
    token = signup(client)
    llm.script = [
        call("search_hospitals", {"department": "피부과", "district": "수성구", "language": "en"}),
        say("Two clinics found."),
        say("Second answer."),
    ]
    first = ask(client, token, "my email is kim.test@example.com, clinics in Suseong-gu", language="en").json()["session_id"]
    second = ask(client, token, "hello again", language="en").json()["session_id"]

    r = client.get("/api/v1/chatbot/sessions", headers=auth(token))
    assert r.status_code == 200
    assert [s["id"] for s in r.json()] == [second, first]  # 최근 대화가 먼저
    assert r.json()[1]["title"].startswith("my email is [email]")

    r = client.get(f"/api/v1/chatbot/sessions/{first}", headers=auth(token))
    assert r.status_code == 200
    body = r.json()
    assert [(m["role"], m["content"]) for m in body["messages"]] == [
        ("user", "my email is [email], clinics in Suseong-gu"), ("assistant", "Two clinics found.")]
    assert "cards" not in body and "state" not in body  # 카드·상태(초안)는 돌려주지 않음


def test_session_list_and_detail_are_mine_only(client, llm):
    mine = signup(client)
    other = signup(client, email="patient2@example.com")
    llm.script = [say("Hello!")]
    sid = ask(client, mine, "hi").json()["session_id"]
    assert client.get("/api/v1/chatbot/sessions", headers=auth(other)).json() == []
    r = client.get(f"/api/v1/chatbot/sessions/{sid}", headers=auth(other))
    assert r.status_code == 404 and r.json()["code"] == "not_found"
    assert client.get("/api/v1/chatbot/sessions/not-a-uuid", headers=auth(mine)).status_code == 404
    assert client.get("/api/v1/chatbot/sessions").status_code == 401
    assert client.get("/api/v1/chatbot/sessions?limit=0", headers=auth(mine)).json()["code"] == "validation"
