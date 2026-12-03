"""챗봇 오케스트레이터 — 사용자 메시지 1개를 받아 도구를 골라 부르고 답 + 카드를 돌려준다.

흐름 (subject/plan.md 12-3)
    사용자 메시지 → (앞단 안전 검사 safety.check) → LLM이 도구 선택 → 도구 실행 → 결과를 LLM에 돌려줌 → … → 최종 답
- 도구 호출은 한 턴에 max_steps번까지, 시간은 turn_budget초까지 (12/2). 넘으면 도구 없이 답만 받는다
- 화면 카드는 **도구 결과에서 코드가 만든다** (LLM이 숫자·병원 정보를 다시 쓰지 않음)
- 대화 상태(ConversationState)는 호출하는 쪽(백엔드)이 저장·복원한다. 여기서는 메모리 객체만 다룸
- 챗봇(handle)은 요청서 **초안**(state.booking_draft)까지만 만든다. 제출은 환자가 화면의 [제출] 버튼을 눌렀을 때
  앱이 `submit_draft()`를 부른다 (LLM이 부르는 도구가 아님 → 모델이 마음대로 제출할 수 없다)
"""

from __future__ import annotations

import logging
import re

from dataclasses import dataclass, field
from datetime import date, datetime, time, timezone
from time import monotonic
from typing import Any, Callable, Protocol

from ai.agent.prompts.orchestrator import LANGUAGE_NAMES, build_system_prompt
from ai.agent.tools.booking_store import BookingError, BookingGateway, BookingStore
from ai.agent.tools.registry import JSON, ToolContext, ToolRegistry
from ai.llm import safety
from ai.llm.config import get_settings
from ai.llm.client import LLMResponse, Message, TextFn, tool_result_message

log = logging.getLogger(__name__)

# 도구 이름 → 화면 카드 종류. 결과가 오류이거나 비어 있으면 카드를 만들지 않는다
CARD_TYPES = {
    "search_hospitals": "hospital_list",
    "recommend_hospitals": "hospital_suggestions",
    "get_hospital": "hospital_detail",
    "get_prices": "price_list",
    "retrieve_docs": "sources",
    "check_availability": "time_slots",
    "prepare_booking_request": "booking_draft",
    "get_my_bookings": "booking_list",
    "open_aftercare_thread": "aftercare_thread",
    "draft_hospital_question": "hospital_question",
}


# 진행 상태 알림 (12/1, 챗봇 스트리밍): 도구를 부르기 직전에 도구 이름, 번역 직전에 "translate".
# 화면이 "병원 찾는 중…"처럼 보여 주는 데만 쓴다 — 도구 인자·결과·대화 글은 넘기지 않는다
ProgressFn = Callable[[str], None]


class ChatLLM(Protocol):
    def chat(self, messages: list[Message], *, tools=None, service: str = ..., **kwargs) -> LLMResponse: ...


@dataclass
class ConversationState:
    language: str = "en"
    patient_id: str | None = None
    residency: str | None = None  # "short_term" | "resident" | None
    residency_locked: bool = False  # 계정(가입 3문항)에서 온 값이면 대화로 바꾸지 않음 (결정 28)
    history: list[Message] = field(default_factory=list)  # system 메시지 제외
    booking_draft: JSON | None = None  # 마지막으로 만든 요청서 초안 (제출 전)
    timezone: str = "UTC"  # 환자 프로필의 IANA 시간대 (요청서 patient_timezone)


@dataclass
class SubmitResult:
    ok: bool
    booking: JSON | None = None
    text: str = ""
    error: JSON | None = None  # {"code", "message", "detail"} — 코드는 docs/backend-contracts.md 4절과 같음


@dataclass
class ToolTrace:
    name: str
    arguments: JSON
    ok: bool


@dataclass
class ChatReply:
    text: str
    cards: list[JSON]
    trace: list[ToolTrace]
    ai_generated: bool = True  # 화면에 "AI 생성" 표시 (인공지능기본법 제31조, docs/agent-spec.md)
    blocked: bool = False  # 앞단 검사에서 막힌 경우 (응급 → 119 안내)
    safety_categories: list[str] = field(default_factory=list)  # 앞단 검사가 붙인 분류 (기록·통계용)
    medical_notice: bool = False  # 화면에 "의료 상담이 아닙니다" 고지를 함께 보여줄지
    truncated: bool = False  # 도구 호출 한도에 걸린 경우
    user_text: str = ""  # 개인정보를 가린 사용자 메시지 (저장용). 응급이면 원문 대신 "[emergency message]"


def _card(tool: str, result: JSON) -> JSON | None:
    kind = CARD_TYPES.get(tool)
    if not kind or "error" in result:
        return None
    if tool == "prepare_booking_request" and result.get("status") == "needs_info" and result.get("hospital_id"):
        # 빈칸이 있으면 글로 묻지 않고 화면 예약 폼으로 (12/1, human in the loop): 아는 값은 채우고 빈칸은 환자가 직접
        return {"type": "booking_form", "data": {"hospital_id": result["hospital_id"], "hospital_name_en": result.get("hospital_name_en"),
                                                 "known": result.get("known") or {}, "missing": result.get("missing") or []}}
    if tool == "prepare_booking_request" and result.get("status") != "draft":
        return None
    if tool == "open_aftercare_thread" and result.get("status") != "opened":
        return None
    if tool == "search_hospitals" and not result.get("hospitals"):
        return None
    if tool == "recommend_hospitals" and not result.get("suggestions"):
        return None
    if tool == "get_prices" and result.get("guide_link"):
        # 서버: 숫자 대신 가격 가이드 화면으로 가는 버튼 (시술 이름·진료과로 걸러서 열림, 2026-11-26)
        return {"type": "price_guide", "data": {k: v for k, v in result["guide_link"].items() if v}}
    if tool == "get_prices" and not result.get("prices"):
        return None
    if tool == "retrieve_docs" and not result.get("documents"):
        return None
    if tool == "get_my_bookings" and not result.get("bookings"):
        return None
    if tool == "check_availability" and not result.get("slots"):
        return None
    return {"type": kind, "data": {k: v for k, v in result.items() if not k.startswith("_")}}


_HANGUL = re.compile(r"[가-힣]")
_LETTER = re.compile(r"[^\W\d_]")
_BRACKETS = re.compile(r"[(\[（【][^)\]）】]*[)\]）】]")


def needs_translation(text: str, language: str) -> bool:
    """설정 언어가 한국어가 아닌데 답 글자의 30% 넘게 한글이면 True. 괄호 안(병원 한국어 이름 등)은 빼고 센다.
    일본어 화면 + 한국어 질문에 모델이 프롬프트 지시를 어기고 한국어로 답한 사례 (2026-11-26)"""
    if language == "ko" or language not in LANGUAGE_NAMES:
        return False
    body = _BRACKETS.sub("", text)
    letters = _LETTER.findall(body)
    return len(letters) >= 10 and len(_HANGUL.findall(body)) / len(letters) > 0.3


# 지원하지 않는 언어 (11/30): 화면 언어 6개(한국어·영어·중국어 간체·번체·베트남어·일본어)의 글자 = 한글·로마자(베트남어
# 성조 글자 포함)·한자·가나. 글자의 절반 넘게 이 밖의 글자(태국·키릴·아랍·데바나가리 문자 등)면 LLM을 부르지 않고 영어로 고정 안내.
# 로마자 언어(프랑스어·스페인어 등)는 영어·베트남어와 글자가 같아 여기서 못 잡음 → 지금처럼 화면 언어로 답함
UNSUPPORTED_LANGUAGE_REPLY = (
    "Sorry, this language isn't supported yet. "
    "Please write in English, 한국어, 简体中文, 繁體中文, Tiếng Việt or 日本語."
)
_SUPPORTED_LETTER = re.compile(
    "[A-Za-z\u00c0-\u024f\u1e00-\u1eff\uff21-\uff3a\uff41-\uff5a"  # 로마자 (베트남어 성조 글자·전각 포함)
    "\u1100-\u11ff\u3130-\u318f\uac00-\ud7a3"  # 한글
    "\u3040-\u30ff\u31f0-\u31ff\uff66-\uff9f"  # 가나
    "\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002ffff]"  # 한자
)


def is_unsupported_language(text: str) -> bool:
    """글자(숫자·기호·이모지 제외)의 절반 넘게 지원 언어의 글자가 아니면 True. 글자가 2개 미만이면 False."""
    letters = [c for c in text if c.isalpha()]
    if len(letters) < 2:
        return False
    other = sum(1 for c in letters if not _SUPPORTED_LETTER.match(c))
    return other / len(letters) > 0.5


def _trim(history: list[Message], max_messages: int) -> list[Message]:
    """오래된 턴부터 버린다. 도구 호출·결과 쌍이 끊기지 않게 user 메시지 경계에서만 자른다."""
    if len(history) <= max_messages:
        return history
    starts = [i for i, m in enumerate(history) if m["role"] == "user"]
    for i in starts:
        if len(history) - i <= max_messages:
            return history[i:]
    return history[starts[-1]:] if starts else history


class Orchestrator:
    def __init__(
        self,
        llm: ChatLLM,
        registry: ToolRegistry,
        *,
        max_steps: int = 5,
        max_history: int = 40,
        safety_check: Callable[[str, str], safety.SafetyResult] | None = safety.check,
        today: Callable[[], date] = date.today,
        store: BookingGateway | None = None,
        hospitals: Any = None,  # 실제 병원 DB 게이트웨이 (ToolContext.hospitals). 없으면 가상 병원
        turn_budget: float | None = None,  # 한 턴에서 도구를 더 부를 수 있는 시간(초). None이면 설정값, 0이면 제한 없음
        clock: Callable[[], float] = monotonic,
    ):
        self.store = store or BookingStore()
        self.hospitals = hospitals  # 백엔드 booking.service가 생기면 교체
        self.llm = llm
        self.registry = registry
        self.max_steps = max_steps
        self.turn_budget = get_settings().chat_turn_budget_seconds if turn_budget is None else turn_budget
        self._clock = clock
        self.max_history = max_history
        self.safety_check = safety_check  # ai/llm/safety.py — None이면 검사 없이 통과 (테스트용)
        self._today = today

    def submit_draft(self, state: ConversationState, consents: list[JSON]) -> SubmitResult:
        """환자가 요청서 카드의 [제출]을 눌렀을 때 앱이 부른다. consents = [{"kind": "privacy", "version": "v1"}, ...]

        성공하면 pending 요청이 생기고 초안은 비워진다. 대화 기록에 제출 사실을 남겨, 다음 턴에 모델이
        "보냈다/안 보냈다"를 정확히 알게 한다.
        """
        if not hasattr(self.store, "create_request"):  # 서비스가 주입한 읽기 전용 게이트웨이
            raise NotImplementedError("submit_draft는 eval·시연 전용(BookingStore 필요). 서비스는 프론트가 "
                                      "POST /hospitals/{id}/booking-requests 로 제출한다")
        draft = state.booking_draft
        if draft is None:
            return SubmitResult(False, error=BookingError("validation", "제출할 요청서 초안이 없습니다").as_dict())
        now = datetime.combine(self._today(), time(), tzinfo=timezone.utc)
        try:
            booking = self.store.create_request(
                state.patient_id, draft, consents, residency=state.residency,
                patient_timezone=state.timezone, today=now,
            )
        except BookingError as e:
            return SubmitResult(False, error=e.as_dict())
        state.booking_draft = None
        text = (f"[Submitted] The consultation request to {booking['hospital_name_en']} was submitted "
                f"(id {booking['id']}, status: pending). The hospital will confirm, decline, or propose another time.")
        if state.history and state.history[-1]["role"] == "assistant" and not state.history[-1].get("tool_calls"):
            state.history[-1] = {**state.history[-1], "content": f"{state.history[-1]['content']}\n{text}"}  # 연속 assistant 메시지 방지
        else:
            state.history.append({"role": "assistant", "content": text})
        return SubmitResult(True, booking=booking, text=text)

    def handle(self, state: ConversationState, user_text: str, extra_context: str | None = None,
               on_progress: ProgressFn | None = None, on_text: TextFn | None = None) -> ChatReply:
        """extra_context: 이번 턴에만 시스템 프롬프트에 덧붙이는 맥락 (보여 준 병원 목록, 요청서 초안, 제출 알림 등).
        on_progress: 진행 상태 알림 (위 ProgressFn). on_text: 답 글 조각 (ai/llm/client.py TextFn — None = 지금까지 보낸 글 지우기).
        LLM이 글을 쓰다가 도구를 부르거나, 답을 번역해야 하면 None을 보낸다 → 최종 글은 ChatReply.text가 기준.
        알림이 실패해도 답은 만든다"""
        def progress(step: str) -> None:
            if on_progress is None:
                return
            try:
                on_progress(step)
            except Exception:  # noqa: BLE001 — 화면 알림 실패가 답을 막으면 안 됨
                log.warning("progress callback failed", exc_info=False)

        streamed = False  # 지금 화면에 이번 호출의 글 조각이 나가 있는지

        def text_piece(piece: str | None) -> None:
            nonlocal streamed
            streamed = piece is not None
            try:
                on_text(piece)  # type: ignore[misc]
            except Exception:  # noqa: BLE001
                log.warning("text callback failed", exc_info=False)

        def clear_text() -> None:
            if streamed:
                text_piece(None)

        verdict = self.safety_check(user_text, state.language) if self.safety_check else None
        if verdict and verdict.action == "block":
            # 응급: LLM 호출 없이 고정 문구. 기록에는 원문 대신 표시만 남긴다
            state.history += [
                {"role": "user", "content": "[emergency message]"},
                {"role": "assistant", "content": verdict.reply},
            ]
            return ChatReply(
                text=verdict.reply, cards=[], trace=[], blocked=True, ai_generated=False,
                safety_categories=verdict.categories, user_text="[emergency message]",
            )
        if verdict:
            user_text = verdict.text  # 개인정보 마스킹된 글만 LLM·기록·도구에 전달
        if is_unsupported_language(user_text):
            # 지원하지 않는 언어: LLM 없이 영어 고정 안내 (응급 검사 뒤 — 응급이면 위에서 119 안내가 먼저, 11/30)
            state.history += [
                {"role": "user", "content": user_text},
                {"role": "assistant", "content": UNSUPPORTED_LANGUAGE_REPLY},
            ]
            return ChatReply(text=UNSUPPORTED_LANGUAGE_REPLY, cards=[], trace=[], ai_generated=False, user_text=user_text)
        guard_note = verdict.note if verdict and verdict.action == "guard" else None
        categories = verdict.categories if verdict else []

        base = _trim(state.history, self.max_history)
        said = [m["content"] for m in base if m.get("role") == "user" and isinstance(m.get("content"), str)] + [user_text]
        ctx = ToolContext(
            patient_id=state.patient_id, language=state.language, residency=state.residency, last_user_text=user_text,
            user_texts=said,
            residency_locked=state.residency_locked, timezone=state.timezone, store=self.store, today=self._today(), hospitals=self.hospitals,
        )
        system = {
            "role": "system",
            "content": build_system_prompt(
                today=self._today().isoformat(),
                language=state.language,
                logged_in=bool(state.patient_id),
                residency=state.residency,
                extra_context=extra_context,
            ),
        }
        turn: list[Message] = [{"role": "user", "content": user_text}]
        specs = self.registry.openai_specs()
        cards: list[JSON] = []
        trace: list[ToolTrace] = []
        truncated = False

        def ask(with_tools: bool) -> LLMResponse:
            # guard 지시는 이번 턴 호출에만 붙이고 대화 기록에는 남기지 않는다
            extra = [{"role": "system", "content": guard_note}] if guard_note else []
            # 답 언어 = 화면에서 고른 언어. 시스템 프롬프트 맨 앞 규칙만으로는 일본어 화면 + 한국어 질문에 한국어로 답해서
            # 매 호출 사용자 글 바로 앞에 한 번 더 (2026-11-26)
            name = LANGUAGE_NAMES.get(state.language)
            lang = [{"role": "system", "content": f"Write your reply to the user in {name} only, whatever language "
                                                  "the user wrote in; translate Korean tool text, and use name_en for hospitals unless replying in Korean."}] if name else []
            msgs = [system, *base, *lang, *extra, *turn]  # guard 지시가 사용자 글 바로 앞
            kw = {"on_text": text_piece} if on_text is not None else {}  # 글 조각을 받을 쪽이 있을 때만 stream
            res = self.llm.chat(msgs, tools=specs if with_tools else None, service="chatbot", **kw)
            if res.tool_calls:
                clear_text()  # 도구를 부르기 전 "찾아볼게요" 같은 글은 최종 답이 아님
            return res

        started = self._clock()
        res = ask(True)
        steps = 0
        while res.tool_calls:
            # 횟수 한도 또는 시간 한도 (12/2): 모델이 느린 날 도구를 계속 부르며 한 턴이 1분을 넘기지 않게
            if steps >= self.max_steps or (self.turn_budget and self._clock() - started > self.turn_budget):
                truncated = True
                break
            steps += 1
            turn.append(res.as_assistant_message())
            for tc in res.tool_calls:
                progress(tc.name)
                result = self.registry.run(tc.name, tc.arguments, ctx)
                trace.append(ToolTrace(tc.name, tc.arguments, ok="error" not in result))
                turn.append(tool_result_message(tc.id, tc.name, result))
                if card := _card(tc.name, result):
                    cards = [c for c in cards if c["type"] != card["type"]] + [card]  # 같은 종류는 최신 것만
                    if card["type"] == "booking_draft":
                        state.booking_draft = card["data"]["draft"]
            res = ask(True)

        if truncated:
            # 도구를 더 부르려 했지만 한도 → 호출 요청은 버리고, 지금까지 결과로만 답하게 한다
            turn.append({"role": "user", "content": "(system) Tool or time limit reached. Answer now with what you have, and say what is still missing."})
            res = ask(False)
            turn.pop()

        text = (res.text or "").strip()
        if needs_translation(text, state.language):
            # 설정 언어로 한 번 더 옮긴다 (도구 없이 1번). 실패하면 원래 답 그대로
            name = LANGUAGE_NAMES[state.language]
            clear_text()  # 다른 언어로 쓴 글은 지우고 번역본을 최종 답으로
            progress("translate")
            try:
                fixed = self.llm.chat([
                    {"role": "system", "content": f"Translate the assistant message into {name}. Keep hospital names in "
                                                  "English or as written, keep phone numbers, numbers, lists and formatting. "
                                                  "Output only the translation."},
                    {"role": "user", "content": text},
                ], service="chatbot")
                text = (fixed.text or "").strip() or text
            except Exception:  # noqa: BLE001 — 번역이 안 돼도 답은 보낸다
                pass
        turn.append({"role": "assistant", "content": text})
        state.residency = ctx.residency  # record_residency가 바꿨을 수 있음
        state.history = base + turn
        return ChatReply(
            text=text, cards=cards, trace=trace, truncated=truncated,
            # 비자는 의료 판단이 아니라 "의료 상담 아님" 고지를 붙이지 않는다
            safety_categories=categories, medical_notice=bool(set(categories) - safety.NON_MEDICAL_CATEGORIES), user_text=user_text,
        )
