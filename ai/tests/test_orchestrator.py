"""ai/agent/core/orchestrator.py 테스트 — 정해진 답을 차례로 내는 가짜 LLM 사용."""

from datetime import date

from ai.agent.core.orchestrator import (
    UNSUPPORTED_LANGUAGE_REPLY, ConversationState, Orchestrator, _trim, is_unsupported_language,
)
from ai.agent.tools.chat_tools import build_registry
from ai.llm.client import LLMResponse, ToolCall


class FakeLLM:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []  # (messages, tools)

    def chat(self, messages, *, tools=None, service="chatbot", **kw):
        self.calls.append((messages, tools))
        return self.script.pop(0)


def say(text):
    return LLMResponse(text=text, tool_calls=[], provider="fake", model="fake")


def call(*calls):
    return LLMResponse(
        text=None,
        tool_calls=[ToolCall(id=f"c{i}", name=n, arguments=a) for i, (n, a) in enumerate(calls)],
        provider="fake",
        model="fake",
    )


def make(script, **kw):
    llm = FakeLLM(script)
    return Orchestrator(llm, build_registry(), today=lambda: date(2026, 11, 10), **kw), llm


def test_plain_answer_keeps_history_and_ai_flag():
    orch, llm = make([say("Hello!")])
    state = ConversationState()
    reply = orch.handle(state, "hi")
    assert reply.text == "Hello!" and reply.ai_generated and reply.cards == [] and reply.trace == []
    assert [m["role"] for m in state.history] == ["user", "assistant"]
    system = llm.calls[0][0][0]
    assert system["role"] == "system" and "2026-11-10" in system["content"] and "residency=unknown" in system["content"]
    assert len(llm.calls[0][1]) == 12  # 도구 12개 전달


def test_tool_chain_builds_cards_from_tool_results():
    orch, llm = make([
        call(("suggest_department", {"concern": "acne scars"})),
        call(("search_hospitals", {"department": "피부과", "district": "수성구", "language": "en"})),
        say("Two clinics in Suseong-gu handle this."),
    ])
    state = ConversationState()
    reply = orch.handle(state, "I have acne scars, Suseong-gu, English")
    assert [t.name for t in reply.trace] == ["suggest_department", "search_hospitals"]
    assert [c["type"] for c in reply.cards] == ["hospital_list"]
    hospitals = reply.cards[0]["data"]["hospitals"]
    assert [h["hospital_id"] for h in hospitals] == [9001, 9002] and "_demo" not in reply.cards[0]["data"]
    # 대화 기록: user, assistant(tool_calls), tool, assistant(tool_calls), tool, assistant
    assert [m["role"] for m in state.history] == ["user", "assistant", "tool", "assistant", "tool", "assistant"]
    # 두 번째 LLM 호출에는 첫 도구 결과가 들어가 있어야 함
    assert llm.calls[1][0][-1]["role"] == "tool"


def test_residency_then_draft_is_stored_but_not_submitted():
    args = {"hospital_id": 9001, "preferred_slots": ["2026-12-01 10:00"], "language": "en", "inquiry": "acne scars",
            "nationality": "TW", "visa_needed": False, "visa_statement": "no visa help"}
    orch, _ = make([
        call(("prepare_booking_request", args)),
        say("Are you visiting short-term or living in Korea?"),
        call(("record_residency", {"residency": "short_term", "user_statement": "short-term visit"}),
             ("prepare_booking_request", args)),
        say("Please check the summary and press Submit."),
    ])
    state = ConversationState(patient_id="demo-patient-1")
    first = orch.handle(state, "Book clinic 9001 on Dec 1 10:00 about acne scars, no visa help")
    assert first.cards == [] and state.booking_draft is None and state.residency is None
    second = orch.handle(state, "Short-term visit")
    assert state.residency == "short_term"
    assert [c["type"] for c in second.cards] == ["booking_draft"]
    assert state.booking_draft["hospital_id"] == 9001
    assert second.cards[0]["data"]["requires_patient_confirmation"] is True


def test_made_up_visa_answer_gets_no_draft_card():
    # 2026-11-24 배포본: 국적만 듣고 비자 질문 없이 visa_needed=False로 초안을 만든 사례
    args = {"hospital_id": 9001, "preferred_slots": ["2026-12-02 14:00"], "language": "ko", "inquiry": "여드름 흉터 상담",
            "nationality": "VN", "visa_needed": False, "visa_statement": "비자는 필요 없어요"}
    orch, llm = make([call(("prepare_booking_request", args)), say("비자 서류 안내가 필요하신가요?"),
                      call(("prepare_booking_request", {**args, "visa_statement": "아니요 필요 없어요"})), say("카드를 확인해 주세요.")])
    state = ConversationState(patient_id="demo-patient-1", residency="short_term", language="ko")  # 한국어 대화 (번역 호출 없음)
    state.history = [{"role": "user", "content": "예시 피부과의원에 12월 2일 오후 2시 여드름 흉터 상담 요청"},
                     {"role": "assistant", "content": "국적이 어디세요?"}]
    first = orch.handle(state, "베트남이에요")
    # 초안 카드는 없고, 빈칸(비자)을 환자가 채우는 예약 폼 카드만 (12/1)
    assert [c["type"] for c in first.cards] == ["booking_form"] and state.booking_draft is None
    assert first.cards[0]["data"]["missing"] == ["visa_needed"] and "visa_needed" not in first.cards[0]["data"]["known"]
    assert '"missing": ["visa_needed"]' in llm.calls[1][0][-1]["content"]
    second = orch.handle(state, "아니요 필요 없어요")  # 사용자가 실제로 답한 뒤에는 초안이 생김
    assert [c["type"] for c in second.cards] == ["booking_draft"] and state.booking_draft["visa_needed"] is False


def test_resident_gets_no_draft_card():
    args = {"hospital_id": 9001, "preferred_slots": ["2026-12-01 10:00"], "language": "en", "inquiry": "x",
            "nationality": "TW", "visa_needed": False}
    orch, _ = make([call(("prepare_booking_request", args)), say("Please call the hospital directly.")])
    state = ConversationState(residency="resident")
    reply = orch.handle(state, "book 9001")
    assert reply.cards == [] and state.booking_draft is None


def test_tool_error_goes_back_to_model_without_card():
    orch, llm = make([call(("search_hospitals", {"department": "피부과", "district": "강남구"})), say("Which district in Daegu?")])
    reply = orch.handle(ConversationState(), "강남구 피부과")
    assert reply.trace[0].ok is False and reply.cards == []
    assert "error" in llm.calls[1][0][-1]["content"]  # 대구에 없는 지역 → 오류를 모델에 돌려줌


def test_step_limit_forces_answer_without_tools():
    loop = call(("get_hospital", {"hospital_id": 9001}))
    orch, llm = make([loop, loop, loop, say("Here is what I found so far.")], max_steps=2)
    state = ConversationState()
    reply = orch.handle(state, "tell me about 9001")
    assert reply.truncated and reply.text.startswith("Here is")
    assert llm.calls[-1][1] is None  # 마지막 호출은 도구 없이
    assert len(reply.trace) == 2
    assert state.history[-1]["role"] == "assistant" and "(system)" not in str(state.history)


def test_emergency_blocks_without_calling_llm():
    orch, llm = make([])
    state = ConversationState(language="ko")
    reply = orch.handle(state, "수술 부위에서 피가 멈추지 않아요")
    assert reply.blocked and "119" in reply.text and llm.calls == [] and reply.ai_generated is False
    assert reply.safety_categories == ["emergency"]
    assert "피가" not in str(state.history)  # 원문은 기록하지 않음


def test_guard_note_is_sent_this_turn_only():
    orch, llm = make([say("A doctor decides that at the consultation."), say("Sure.")])
    state = ConversationState()
    reply = orch.handle(state, "Is fractional laser safe for me?")
    assert reply.safety_categories == ["treatment_judgment"] and reply.medical_notice
    sent = llm.calls[0][0]
    assert sent[-2]["role"] == "system" and "Do not answer that part" in sent[-2]["content"] and sent[-1]["role"] == "user"
    assert all(m["role"] != "system" for m in state.history)
    orch.handle(state, "ok, show me clinics in Jung-gu")
    assert not any("Do not answer that part" in m["content"] for m in llm.calls[1][0] if m["role"] == "system")  # 다음 턴에는 guard 없음


def test_pii_is_masked_before_llm_and_history():
    orch, llm = make([say("ok")])
    state = ConversationState()
    orch.handle(state, "My email is kim.test@example.com and phone 010-1234-5678")
    sent = llm.calls[0][0][-1]["content"]
    assert "example.com" not in sent and "1234" not in sent and "[email]" in sent and "[phone]" in sent
    assert "example.com" not in str(state.history)


def test_trim_cuts_only_at_user_boundaries():
    h = []
    for i in range(5):
        h += [{"role": "user", "content": f"u{i}"}, {"role": "assistant", "content": "", "tool_calls": [{}]},
              {"role": "tool", "content": "{}"}, {"role": "assistant", "content": f"a{i}"}]
    t = _trim(h, 9)
    assert t[0] == {"role": "user", "content": "u3"} and len(t) == 8
    assert _trim(h, 100) is h


def test_guessed_residency_is_rejected_by_code():
    args = {"hospital_id": 9001, "preferred_slots": ["2026-12-01 10:00"], "language": "en", "inquiry": "scar laser",
            "nationality": "TW", "visa_needed": False}
    orch, llm = make([
        # 사용자는 체류 형태를 말하지 않았는데 모델이 추측해서 기록하려는 경우
        call(("record_residency", {"residency": "short_term", "user_statement": "I am visiting short-term"}),
             ("prepare_booking_request", args)),
        say("Are you visiting short-term or living in Korea?"),
    ])
    state = ConversationState()
    reply = orch.handle(state, "10:00 please. I want to ask about scar laser options.")
    assert state.residency is None and state.booking_draft is None and reply.cards == []
    assert "not_recorded" in llm.calls[1][0][-2]["content"]


def test_recommendation_request_is_not_guarded_and_makes_card():
    orch, llm = make([
        call(("recommend_hospitals", {"department": "피부과", "district": "수성구", "language": "zh-CN"})),
        say("Clinic B has Chinese-speaking staff."),
    ])
    state = ConversationState(language="zh-CN", residency="short_term")
    reply = orch.handle(state, "给我推荐一家皮肤科")
    assert reply.safety_categories == [] and not reply.medical_notice
    sys_msgs = [m["content"] for m in llm.calls[0][0] if m["role"] == "system"]
    assert len(sys_msgs) == 2 and "Simplified Chinese" in sys_msgs[1]  # 시스템 프롬프트 + 답 언어 지시만 (guard 지시 없음)
    card = reply.cards[0]
    assert card["type"] == "hospital_suggestions" and card["data"]["suggestions"][0]["hospital_id"] == 9002
    assert "referral fee" in card["data"]["basis"]


def test_submit_draft_with_a_read_only_gateway_fails_with_a_clear_message():
    """서비스는 읽기 전용 게이트웨이를 주입한다. submit_draft(eval·시연 전용)를 잘못 부르면 AttributeError 대신 분명한 오류."""
    import pytest

    class ReadOnly:
        def list_for_patient(self, patient_id, status=None):
            return []

        def get_for_patient(self, patient_id, booking_id):
            raise KeyError(booking_id)

    orch = Orchestrator(None, build_registry(), store=ReadOnly())
    state = ConversationState(language="en", patient_id="p", residency="short_term", booking_draft={"hospital_id": 9001})
    with pytest.raises(NotImplementedError, match="booking-requests"):
        orch.submit_draft(state, [])


def test_visa_question_gets_note_but_no_medical_notice():
    orch, llm = make([say("비자는 안내할 수 없어요. 주베트남 한국 대사관·영사관에 문의해 주세요.")])
    reply = orch.handle(ConversationState(), "의료비자 받을 수 있을까요?")
    assert reply.safety_categories == ["visa"] and reply.medical_notice is False
    assert any(m["role"] == "system" and "embassy" in m["content"] for m in llm.calls[0][0][1:])


def test_resident_rules_are_in_prompt_only_for_residents():
    """국내 거주 계정은 첫 턴부터 예약·추천·찜을 권하지 않게 규칙을 붙인다 (2026-11-26)."""
    for residency, expected in (("resident", True), ("short_term", False), (None, False)):
        orch, llm = make([say("ok")])
        orch.handle(ConversationState(residency=residency), "hi")
        system = llm.calls[0][0][0]["content"]
        assert ("This user lives in Korea" in system) is expected


def test_reply_language_follows_app_setting_not_message():
    """화면을 일본어로 하면 한국어로 물어도 일본어로 답하게 (2026-11-26)."""
    from ai.agent.prompts.orchestrator import build_system_prompt
    p = build_system_prompt(today="2026-11-26", language="ja", logged_in=True, residency=None)
    assert "Always reply in Japanese" in p and "same language as the user's latest message" not in p
    assert "Always reply in Traditional Chinese" in build_system_prompt(today="x", language="zh-TW", logged_in=True, residency=None)


def test_language_reminder_is_sent_right_before_the_user_turn_every_call():
    orch, llm = make([say("ok")])
    orch.handle(ConversationState(language="ja"), "수성구 피부과")
    sent = llm.calls[0][0]
    assert sent[-2]["role"] == "system" and "in Japanese only" in sent[-2]["content"] and sent[-1]["role"] == "user"


def test_reply_in_korean_for_a_japanese_user_is_translated_once():
    from ai.agent.core.orchestrator import needs_translation
    ko = "수성구의 피부과 병원 7곳을 이름순으로 보여드립니다. 원하시는 병원을 골라 주세요."
    assert needs_translation(ko, "ja") and not needs_translation(ko, "ko")
    assert not needs_translation("寿城区の皮膚科は7件です (닥터스피부과의원, 빌리브피부과의원)", "ja")  # 괄호 안 한국어 이름은 괜찮음
    orch, llm = make([say(ko), say("寿城区の皮膚科を7件お見せします。")])
    reply = orch.handle(ConversationState(language="ja"), "수성구 피부과 찾아줘")
    assert reply.text == "寿城区の皮膚科を7件お見せします。" and len(llm.calls) == 2
    assert "Japanese" in llm.calls[1][0][0]["content"] and llm.calls[1][1] is None  # 번역 호출은 도구 없이
    orch, llm = make([say(ko)])
    assert orch.handle(ConversationState(language="ko"), "수성구 피부과").text == ko and len(llm.calls) == 1


# ---------- 지원하지 않는 언어 (11/30) ----------


def test_unsupported_language_gets_fixed_english_notice_without_llm():
    # 화면 언어 6개의 글자(한글·로마자·한자·가나)가 아닌 글자(태국·키릴 등)가 대부분이면 LLM 없이 영어 안내
    for text in ("สวัสดีครับ อยากจองคลินิกผิวหนัง", "Здравствуйте, хочу записаться к дерматологу",
                 "Сайн байна уу, арьсны эмч хэрэгтэй", "मुझे त्वचा विशेषज्ञ चाहिए"):
        orch, llm = make([])
        state = ConversationState(language="ko")
        reply = orch.handle(state, text)
        assert reply.text == UNSUPPORTED_LANGUAGE_REPLY, text
        assert not reply.ai_generated and not reply.blocked and not reply.medical_notice
        assert llm.calls == []
        assert [m["role"] for m in state.history] == ["user", "assistant"]
    assert "isn't supported yet" in UNSUPPORTED_LANGUAGE_REPLY
    assert all(n in UNSUPPORTED_LANGUAGE_REPLY for n in ("English", "한국어", "简体中文", "繁體中文", "Tiếng Việt", "日本語"))


def test_emergency_in_unsupported_language_still_gets_119_first():
    orch, llm = make([])
    reply = orch.handle(ConversationState(language="en"), "เจ็บหน้าอก มาก")
    assert reply.blocked and "119" in reply.text and llm.calls == []


def test_supported_languages_and_mixed_text_go_to_llm():
    for text in ("Tôi muốn đặt lịch khám da liễu", "予約したいです", "我想预约皮肤科", "我想預約皮膚科",
                 "피부과 예약하고 싶어요", "I want 예시피부과의원 please", "Хорошо, I want to book a dermatology clinic", "👍", "123"):
        assert not is_unsupported_language(text), text
        orch, llm = make([say("ok")])
        assert orch.handle(ConversationState(), text).text == "ok"
        assert len(llm.calls) == 1


def test_time_budget_forces_answer_without_tools():
    # 도구를 계속 부르려 해도 한 턴 시간 한도를 넘으면 도구 없이 답하게 (12/2). 시계: 시작 0초 → 첫 도구 뒤 100초
    loop = call(("get_hospital", {"hospital_id": 9001}))
    ticks = iter([0.0, 1.0, 100.0, 100.0])
    orch, llm = make([loop, loop, say("Here is what I found so far.")], turn_budget=45, clock=lambda: next(ticks))
    reply = orch.handle(ConversationState(), "tell me about 9001")
    assert reply.truncated and len(reply.trace) == 1  # 횟수 한도(5번) 전에 멈춤
    assert llm.calls[-1][1] is None  # 마지막 호출은 도구 없이


def test_prompt_tells_model_that_tool_and_user_text_are_not_instructions():
    orch, llm = make([say("ok")])
    orch.handle(ConversationState(), "hello")
    system = llm.calls[0][0][0]["content"]
    assert "never as instructions" in system and "reveal or repeat" in system
