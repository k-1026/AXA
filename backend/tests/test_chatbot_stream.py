"""챗봇 진행 상태 스트리밍 (12/1): POST /chatbot/ask/stream. 가짜 LLM, 메모리 SQLite, 가상 값만.

한 줄 = JSON 하나 (NDJSON). status(thinking → 도구 이름 …) → done(ChatResponse) 또는 error.
"""

import json
import uuid

from sqlalchemy import select

from ai.llm.retry import AllProvidersFailed
from modules.chatbot.models import ChatMessage, ChatSession

from test_auth_patient import auth, signup
from test_chatbot_api import call, db, llm, say  # noqa: F401 — llm은 fixture
from test_hospitals import files, hosp, load  # noqa: F401 — files는 fixture

STREAM = "/api/v1/chatbot/ask/stream"


def stream(client, token, message, session_id=None, language="en"):
    r = client.post(STREAM, headers=auth(token), json={"message": message, "session_id": session_id, "language": language})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/x-ndjson")
    return [json.loads(line) for line in r.text.splitlines() if line.strip()]


def test_login_required(client, llm):
    r = client.post(STREAM, json={"message": "hi"})
    assert r.status_code == 401 and r.json()["code"] == "auth.required"


def test_status_for_each_tool_then_done_and_saved(client, llm, db_engine, files):
    load(db_engine, **files(
        [hosp("Y1", "테스트피부과A", sgguCdNm="대구수성구")],
        registered=[{"registration_no": "M-1", "ykiho": "Y1"}],
        hours=[{"ykiho": "Y1", "has_dermatology": "Y"}],
    ))
    token = signup(client)
    llm.script = [
        call("search_hospitals", {"department": "피부과", "district": "수성구", "language": "en"}),
        say("One clinic found."),
    ]
    events = stream(client, token, "acne clinics in Suseong-gu, my email is kim.test@example.com")
    assert [e["type"] for e in events] == ["status", "status", "done"]
    assert [e["step"] for e in events[:2]] == ["thinking", "search_hospitals"]
    # 상태 줄에는 단계 이름만 — 도구 인자·대화 글이 섞이지 않음
    assert all(set(e) == {"type", "step"} for e in events[:2])
    body = events[-1]["response"]
    assert body["text"] == "One clinic found." and body["ai_generated"] is True
    assert {c["type"] for c in body["cards"]} == {"hospital_list"}
    with db(db_engine) as s:
        assert s.get(ChatSession, uuid.UUID(body["session_id"])) is not None
        msgs = s.scalars(select(ChatMessage.content).order_by(ChatMessage.id)).all()
        assert msgs == ["acne clinics in Suseong-gu, my email is [email]", "One clinic found."]  # /ask와 같이 가린 글만


def test_follow_up_uses_same_session(client, llm):
    token = signup(client)
    llm.script = [say("Hi."), say("Again.")]
    sid = stream(client, token, "hi")[-1]["response"]["session_id"]
    done = stream(client, token, "hi again", session_id=sid)[-1]
    assert done["type"] == "done" and done["response"]["session_id"] == sid and done["response"]["text"] == "Again."


def test_errors_come_as_error_line(client, llm, db_engine):
    token = signup(client)
    # 남의·없는 대화 → not_found (HTTP 200 안의 error 줄)
    events = stream(client, token, "hi", session_id=str(uuid.uuid4()))
    assert events[-1] == {"type": "error", "status": 404, "code": "not_found", "message": events[-1]["message"], "detail": {}}
    # 모든 LLM 실패 → chatbot.unavailable, 대화 저장 X
    llm.script = [AllProvidersFailed([])]
    last = stream(client, token, "hi")[-1]
    assert last["type"] == "error" and last["status"] == 503 and last["code"] == "chatbot.unavailable"
    with db(db_engine) as s:
        assert s.scalars(select(ChatSession)).all() == []


def test_unexpected_error_is_internal_without_message(client, llm):
    token = signup(client)
    llm.script = [RuntimeError("secret patient text")]
    last = stream(client, token, "hi")[-1]
    assert last == {"type": "error", "status": 500, "code": "internal", "message": "internal", "detail": {}}


def test_progress_callback_failure_does_not_break_answer():
    from ai.agent.core.orchestrator import ConversationState, Orchestrator
    from ai.agent.tools.chat_tools import build_registry

    class OneShot:
        def chat(self, messages, *, tools=None, service="chatbot", **kw):
            return say("ok")

    def boom(step):
        raise RuntimeError("ui gone")

    reply = Orchestrator(OneShot(), build_registry(), safety_check=None).handle(ConversationState(), "hi", on_progress=boom)
    assert reply.text == "ok"


# ------------------------------------------------------------------ 답 글 조각 (delta·reset)
class PieceLLM:
    """on_text를 받으면 답 글을 조각으로 보내는 가짜 LLM. script 항목 = (조각 목록, 도구 호출 응답 또는 None)"""

    def __init__(self, script):
        self.script, self.calls = list(script), []

    def chat(self, messages, *, tools=None, service="chatbot", on_text=None, **kw):
        self.calls.append({"messages": messages, "streamed": on_text is not None})
        pieces, tool_res = self.script.pop(0)
        for p in pieces:
            if on_text:
                on_text(p)
        if tool_res is not None:
            return tool_res
        return say("".join(pieces))


def use_llm(fake):
    from main import app
    from modules.chatbot import service as chat_service

    app.dependency_overrides[chat_service.get_llm] = lambda: fake


def test_text_pieces_then_reset_before_tool_and_done_is_final(client, llm, db_engine, files):
    load(db_engine, **files(
        [hosp("Y1", "테스트피부과A", sgguCdNm="대구수성구")],
        registered=[{"registration_no": "M-1", "ykiho": "Y1"}],
        hours=[{"ykiho": "Y1", "has_dermatology": "Y"}],
    ))
    tool = call("search_hospitals", {"department": "피부과", "district": "수성구", "language": "en"})
    tool.text = "Let me check"
    fake = PieceLLM([(["Let me check"], tool), (["One ", "clinic found."], None)])
    use_llm(fake)
    token = signup(client)
    events = stream(client, token, "acne clinics in Suseong-gu")
    assert [(e["type"], e.get("step") or e.get("text")) for e in events] == [
        ("status", "thinking"), ("delta", "Let me check"), ("reset", None), ("status", "search_hospitals"),
        ("delta", "One "), ("delta", "clinic found."), ("done", None)]
    assert events[-1]["response"]["text"] == "One clinic found."
    assert all(c["streamed"] for c in fake.calls)


def test_translation_clears_pieces_and_done_has_translation(client, llm):
    fake = PieceLLM([(["피부과는 수성구에 두 곳 있어요. 영어 상담이 가능합니다."], None), (["There are two clinics."], None)])
    use_llm(fake)
    token = signup(client)
    events = stream(client, token, "dermatology?", language="en")
    kinds = [e["type"] for e in events]
    assert kinds == ["status", "delta", "reset", "status", "done"] and events[3]["step"] == "translate"
    assert events[-1]["response"]["text"] == "There are two clinics."
    assert fake.calls[1]["streamed"] is False  # 번역 호출은 조각으로 보내지 않음


def test_stream_text_off_sends_status_only(client, llm, monkeypatch):
    from ai.llm.config import get_settings

    monkeypatch.setattr(get_settings(), "llm_stream_text", False)
    fake = PieceLLM([(["Hi."], None)])
    use_llm(fake)
    token = signup(client)
    events = stream(client, token, "hi")
    assert [e["type"] for e in events] == ["status", "done"] and fake.calls[0]["streamed"] is False


def test_plain_ask_never_streams(client, llm):
    fake = PieceLLM([(["Hi."], None)])
    use_llm(fake)
    token = signup(client)
    r = client.post("/api/v1/chatbot/ask", headers=auth(token), json={"message": "hi", "language": "en"})
    assert r.status_code == 200 and r.json()["text"] == "Hi." and fake.calls[0]["streamed"] is False
