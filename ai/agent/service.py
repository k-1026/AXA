"""챗봇 서비스 층 — 백엔드 라우터가 부르는 유일한 입구 (7a, docs/plan-step7-chat-api.md).

    service = ChatService(llm, sessions=<SessionStore>, bookings=<BookingGateway>)
    response = service.ask(PatientInfo("…", "Asia/Taipei"), session_id, "message", "en")

FastAPI·DB에 의존하지 않는다 → 이 PC에서도 테스트된다. 백엔드는 인증(`current_patient`)·DB 구현·에러 변환만 한다.

맡는 일
- 호출 제한(계정당), 입력 검사(길이·언어 코드), 세션 소유 확인(남의 세션 = not_found)
- 저장된 텍스트 대화 + 상태로 오케스트레이터 맥락을 다시 만든다 (도구 결과는 저장하지 않으므로 "방금 보여 준 병원" 등을 상태에서 복원)
- **제출 확인**: 요청서는 사람이 쓰는 것과 같은 API로 제출된다(결정 3). 다음 대화에서 "초안의 병원에 초안 이후 생긴 내 요청이
  있는지"를 게이트웨이로 확인해 초안을 비우고 모델에게 알린다 (서버 기록이 기준, 어느 화면에서 제출했든 동일)
- 응답 카드를 Pydantic 모델로 검증 (형식이 어긋나면 그 카드만 뺀다)
- 모든 LLM 제공자가 실패하면 `chatbot.unavailable`(503). 제공자 오류 원문은 밖으로 내지 않는다
"""

from __future__ import annotations

import logging
import threading
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from pydantic import ValidationError

from ai.agent.core.orchestrator import ChatLLM, ChatReply, ConversationState, Orchestrator, ProgressFn
from ai.agent.schemas import CARD_ADAPTER, UI_LANGUAGES, ChatResponse
from ai.agent.session_store import JSON, SessionStore, StoredMessage, StoredSession
from ai.agent.tools.booking_store import BookingGateway  # noqa: F401  (이전 경로 ai.agent.service.BookingGateway 유지)
from ai.agent.tools.chat_tools import build_registry
from ai.agent.tools.registry import ToolRegistry
from ai.llm import safety
from ai.llm.client import TextFn
from ai.llm.retry import LLMError

log = logging.getLogger(__name__)

RETENTION_DAYS = 30  # docs/backend-db-schema.md 제안. 법적 기준은 미확인
MAX_SESSIONS_PER_PATIENT = 50
MAX_MESSAGE_CHARS = 1000
HISTORY_MESSAGES = 20  # 모델에게 주는 최근 텍스트 메시지 수
SHOWN_HOSPITALS_KEPT = 10
LANGUAGE_ALIASES = {"zh": "zh-CN", "zh-Hans": "zh-CN", "zh-hans": "zh-CN", "zh-Hant": "zh-TW", "zh-hant": "zh-TW",
                    "zh-cn": "zh-CN", "zh-tw": "zh-TW"}


# 서버에 저장하는 요청서 초안에서 **건강정보가 섞일 수 있는 자유 문장(health_info, inquiry)은 뺀다**
# (backend/AGENTS.md 6절: 건강정보를 health 동의 없이 저장 X). 허용 목록 방식이라 초안에 칸이 늘어도 기본은 저장하지 않는다.
# 화면에 나간 카드의 `request`에는 그대로 있어서 제출에는 지장이 없고, 모델은 대화 기록(텍스트)에서 문의 내용을 다시 읽는다.
DRAFT_KEPT_KEYS = ("hospital_id", "hospital_name_en", "department", "department_code", "preferred_slots",
                   "language", "nationality", "visa_needed")


def persistable_draft(draft: JSON) -> JSON:
    return {k: draft[k] for k in DRAFT_KEPT_KEYS if k in draft}


class ChatServiceError(Exception):
    """백엔드가 `AppError(status, code, message, detail)`로 그대로 바꾼다. 코드는 docs/backend-contracts.md 4절."""

    def __init__(self, status: int, code: str, message: str, detail: JSON | None = None):
        super().__init__(message)
        self.status, self.code, self.message, self.detail = status, code, message, detail or {}


@dataclass(frozen=True)
class PatientInfo:
    """토큰과 계정에서 라우터가 채운다. 요청 본문에서 받지 않는다."""

    patient_id: str
    timezone: str = "UTC"  # patients.timezone
    # patients.residency (가입 때 3문항). 있으면 대화에서 말한 값보다 우선 — 국내 거주로 답한 계정은 대화로 바꿀 수 없음
    residency: str | None = None


class RateLimiter:
    """계정당 분·일 상한 (메모리). 서버리스·다중 인스턴스에서는 인스턴스마다 따로라서 운영에서는 DB·캐시 기반으로 바꾼다.
    기본값은 무료 키 한도를 아끼기 위한 가정이다."""

    def __init__(self, per_minute: int = 10, per_day: int = 150):
        self.per_minute, self.per_day = per_minute, per_day
        self._hits: dict[str, deque[datetime]] = defaultdict(deque)
        self._lock = threading.Lock()  # FastAPI 동기 엔드포인트는 스레드풀에서 돈다

    def check(self, key: str, now: datetime) -> None:
        with self._lock:
            self._check(key, now)

    def _check(self, key: str, now: datetime) -> None:
        hits = self._hits[key]
        while hits and now - hits[0] > timedelta(days=1):
            hits.popleft()
        minute = [t for t in hits if now - t <= timedelta(minutes=1)]
        if len(minute) >= self.per_minute:
            wait = int((minute[0] + timedelta(minutes=1) - now).total_seconds()) + 1
            raise ChatServiceError(429, "rate_limited", "요청이 너무 많습니다", {"retry_after": wait, "limit": "minute"})
        if len(hits) >= self.per_day:
            wait = int((hits[0] + timedelta(days=1) - now).total_seconds()) + 1
            raise ChatServiceError(429, "rate_limited", "오늘 사용 한도를 넘었습니다", {"retry_after": wait, "limit": "day"})
        hits.append(now)


def normalize_language(code: str) -> str:
    code = LANGUAGE_ALIASES.get(code, code)
    if code not in UI_LANGUAGES:
        raise ChatServiceError(422, "validation", "지원하지 않는 언어입니다", {"language": code, "supported": list(UI_LANGUAGES)})
    return code


def _shown_from_cards(cards: list[JSON], previous: list[JSON] | None = None) -> list[JSON] | None:
    """이번 턴에 보여 준 병원 목록(표시 순서). 목록·추천 카드가 있으면 그것으로 갈아 끼운다.
    상세 카드뿐이고 그 병원이 이미 보여 준 목록에 있으면 목록을 그대로 둔다 — 목록 속 병원의 전화번호를 보려고
    상세를 불렀을 때 "첫 번째 병원"이 상세 병원으로 바뀌던 문제 (2026-11-26)"""
    lists = [c for c in cards if c["type"] in ("hospital_list", "hospital_suggestions")]
    details = [c["data"]["hospital_id"] for c in cards if c["type"] == "hospital_detail"]
    if not lists and previous and details and all(d in {h["id"] for h in previous} for d in details):
        return None
    if lists and details:  # 같은 턴에 목록 + 목록 속 병원 상세 → 목록이 기준
        key = "hospitals" if lists[-1]["type"] == "hospital_list" else "suggestions"
        if all(d in {h["hospital_id"] for h in lists[-1]["data"][key]} for d in details):
            cards = [c for c in cards if c["type"] != "hospital_detail"]
    for card in reversed(cards):
        if card["type"] == "hospital_list":
            return [{"id": h["hospital_id"], "name": h["name_en"]} for h in card["data"]["hospitals"]]
        if card["type"] == "hospital_suggestions":
            return [{"id": h["hospital_id"], "name": h["name_en"]} for h in card["data"]["suggestions"]]
        if card["type"] == "hospital_detail":
            d = card["data"]
            return [{"id": d["hospital_id"], "name": d["name_en"]}]
    return None


def build_context(state: JSON, submitted: JSON | None) -> str | None:
    """저장된 상태에서 모델용 맥락을 만든다. 사용자가 쓴 자유 문장(문의 내용·건강정보)은 넣지 않는다 —
    신뢰하는 시스템 영역에 사용자 글이 섞이지 않게 (그 글은 대화 기록에서 이미 보인다)."""
    lines: list[str] = []
    if state.get("shown_hospitals"):
        listed = "; ".join(f"{i}. {h['name']} (id {h['id']})" for i, h in enumerate(state["shown_hospitals"], 1))
        lines.append(f"Hospitals most recently shown to the user, in display order: {listed}. When the user says \"the first one\" "
                     "or \"that clinic\", use these ids; never ask the user for an id.")
    d = state.get("draft")
    if d:
        lines.append(
            "Open request draft (NOT submitted yet): "
            f"hospital {d.get('hospital_name_en')} (id {d.get('hospital_id')}), department {d.get('department')}, "
            f"preferred slots {d.get('preferred_slots')}, language {d.get('language')}, nationality {d.get('nationality')}, "
            f"visa help {d.get('visa_needed')}. If the user changes any detail, call prepare_booking_request again with ALL fields."
        )
    if submitted:
        lines.append(
            f"The patient submitted the request to {submitted.get('hospital_name_en')} (id {submitted.get('id')}, status "
            f"{submitted.get('status')}) since the last message. Say it was sent and the hospital will confirm, decline, or propose "
            "another time; the status can be checked here. The draft is closed."
        )
    if lines:
        lines.append("Earlier tool results are not in the chat history; call the tools again if you need facts.")
    return "\n".join(f"- {x}" for x in lines) if lines else None


class ChatService:
    def __init__(
        self,
        llm: ChatLLM,
        *,
        sessions: SessionStore,
        bookings: BookingGateway,
        registry: ToolRegistry | None = None,
        limiter: RateLimiter | None = None,
        clock: Callable[[], datetime] | None = None,
        safety_check: Callable[[str, str], safety.SafetyResult] | None = safety.check,
        hospitals: Any = None,  # 실제 병원 DB 게이트웨이 (없으면 가상 병원)
    ):
        self.sessions = sessions
        self.bookings = bookings
        self.limiter = limiter or RateLimiter()
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self.orchestrator = Orchestrator(
            llm, registry or build_registry(), store=bookings, safety_check=safety_check,
            today=lambda: self._clock().date(), hospitals=hospitals,
        )

    # ------------------------------------------------------------------ 대화
    def ask(self, patient: PatientInfo, session_id: str | None, message: str, language: str,
            on_progress: ProgressFn | None = None, on_text: TextFn | None = None) -> ChatResponse:
        """on_progress: 진행 상태 알림 (도구 이름·"translate"), on_text: 답 글 조각 (None = 지우기).
        스트리밍 API(`/chatbot/ask/stream`)만 넘긴다. 최종 글은 돌려주는 ChatResponse.text가 기준"""
        message = (message or "").strip()
        if not message:
            raise ChatServiceError(422, "validation", "메시지가 비어 있습니다")
        if len(message) > MAX_MESSAGE_CHARS:
            raise ChatServiceError(422, "validation", "메시지가 너무 깁니다", {"max_chars": MAX_MESSAGE_CHARS})
        language = normalize_language(language)
        self.limiter.check(patient.patient_id, self._clock())

        session: StoredSession | None = None
        if session_id is not None:
            session = self.sessions.get(patient.patient_id, session_id)
            if session is None:
                raise ChatServiceError(404, "not_found", "대화를 찾을 수 없습니다")
        elif self.sessions.count(patient.patient_id) >= MAX_SESSIONS_PER_PATIENT:
            raise ChatServiceError(429, "rate_limited", "저장된 대화가 너무 많습니다. 지난 대화를 지워 주세요",
                                   {"limit": "sessions", "max": MAX_SESSIONS_PER_PATIENT})

        saved: JSON = dict(session.state) if session else {}
        history = [{"role": m.role, "content": m.content} for m in self.sessions.messages(session.id, HISTORY_MESSAGES)] if session else []

        # 제출 확인: 초안의 병원에 초안 이후 생긴 내 요청이 있으면 제출된 것
        submitted = None
        draft = saved.get("draft")
        if draft:
            known = set(saved.get("draft_known_booking_ids", []))
            fresh = [b for b in self.bookings.list_for_patient(patient.patient_id)
                     if b["hospital_id"] == draft["hospital_id"] and b["id"] not in known]
            if fresh:
                # 계약은 목록 순서를 정하지 않는다 → created_at으로 가장 새 것 (같은 날이면 목록 뒤쪽)
                submitted = sorted(fresh, key=lambda b: b.get("created_at") or "")[-1]
                draft = None
                saved.pop("draft", None)
                saved.pop("draft_known_booking_ids", None)

        state = ConversationState(
            language=language, patient_id=patient.patient_id, residency=patient.residency or saved.get("residency"),
            residency_locked=bool(patient.residency),
            history=history, booking_draft=draft, timezone=patient.timezone,
        )
        try:
            reply: ChatReply = self.orchestrator.handle(state, message, extra_context=build_context(saved | {"draft": draft}, submitted),
                                                         on_progress=on_progress, on_text=on_text)
        except LLMError as e:
            log.warning("chat LLM failure: %s", type(e).__name__)  # 제공자 오류 원문은 로그에도 남기지 않는다(입력이 섞일 수 있음)
            raise ChatServiceError(503, "chatbot.unavailable", "지금은 챗봇을 사용할 수 없습니다. 잠시 뒤 다시 시도해 주세요") from e

        cards = self._validated_cards(reply)

        # ---- 저장할 상태
        new_state: JSON = {k: v for k, v in saved.items() if k in ("shown_hospitals",)}
        if state.residency:
            new_state["residency"] = state.residency
        if state.booking_draft:
            new_state["draft"] = persistable_draft(state.booking_draft)
            if state.booking_draft is not draft:  # 이번 턴에 초안이 새로 만들어짐 (카드가 검증에서 빠져도): 이 시점의 내 요청 id를 기억
                new_state["draft_known_booking_ids"] = [b["id"] for b in self.bookings.list_for_patient(patient.patient_id)]
            else:
                new_state["draft_known_booking_ids"] = saved.get("draft_known_booking_ids", [])
        shown = _shown_from_cards([c.model_dump(mode="json") for c in cards], saved.get("shown_hospitals"))
        if shown:
            new_state["shown_hospitals"] = shown[:SHOWN_HOSPITALS_KEPT]

        # ---- 저장 (개인정보를 가린 텍스트만)
        if session is None:
            title = "[emergency message]" if reply.blocked else safety.mask_pii(message)[0][:60]
            session = self.sessions.create(patient.patient_id, language, title, new_state)
        # refused = 고정 문구 턴(응급 차단·지원 안 하는 언어 안내). 화면은 이 값으로 "AI 생성" 표시를 뺌 —
        # 가드(진단·비자 등)에 걸려도 답은 LLM이 쓴 글이라 AI 생성으로 둠 (11/30 코드 검증)
        refused = reply.blocked or not reply.ai_generated
        now = self._clock()
        self.sessions.append(
            session.id,
            # 안전 검사 없이 만든 서비스(safety_check=None)여도 개인정보는 가려서 저장한다
            [StoredMessage("user", safety.mask_pii(reply.user_text)[0], refused, now), StoredMessage("assistant", reply.text, refused, now)],
            new_state,
        )
        return ChatResponse(
            session_id=session.id, text=reply.text, cards=cards, ai_generated=reply.ai_generated,
            blocked=reply.blocked, medical_notice=reply.medical_notice,
        )

    def delete_session(self, patient: PatientInfo, session_id: str) -> None:
        if not self.sessions.delete(patient.patient_id, session_id):
            raise ChatServiceError(404, "not_found", "대화를 찾을 수 없습니다")

    def purge_expired(self) -> int:
        """보관 기간(30일)이 지난 대화 삭제. 백엔드의 정기 작업이 부른다."""
        return self.sessions.purge_older_than(self._clock() - timedelta(days=RETENTION_DAYS))

    # ------------------------------------------------------------------ 내부
    @staticmethod
    def _validated_cards(reply: ChatReply) -> list[Any]:
        out = []
        for card in reply.cards:
            try:
                out.append(CARD_ADAPTER.validate_python(card))
            except ValidationError as e:  # 도구 결과와 카드 모델이 어긋남 → 그 카드만 뺀다 (테스트가 잡아야 하는 버그)
                # 입력값(input)은 남기지 않는다: booking_draft에는 health_info·문의 원문이 들어 있을 수 있음
                log.error("card dropped: %s %s", card.get("type"),
                          [(err["loc"], err["type"]) for err in e.errors(include_input=False, include_url=False)[:1]])
        return out
