"""챗봇 규칙의 백엔드 쪽 (7b). 대화 규칙 자체는 `ai/agent/service.py`의 `ChatService`가 갖고,
여기서는 계정 정보 채우기 · DB 저장소 주입 · 에러 변환만 한다.

- 환자 id·시간대는 토큰과 계정에서 (요청 본문에서 받지 않음), 언어는 요청 값 → 없으면 계정 선호 언어
- 호출 제한은 DB(`DbRateLimiter`, 12/3) + 프로세스 메모리(`RateLimiter`). DB는 저장된 내 질문 수를 세서 서버리스·여러
  인스턴스에서도 같은 값을 본다. 대화를 지우면 그 질문도 지워져 덜 세어지는 한계는 남음 (완전한 해결은 별도 카운터 테이블 — A 마이그레이션)
- `chatbot.unavailable`(503)은 계약 4절에 아직 없음 → 7c 계약 PR에서 추가
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai.agent.core.orchestrator import ChatLLM, ProgressFn
from ai.agent.schemas import ChatResponse
from ai.agent.service import MAX_SESSIONS_PER_PATIENT, ChatService, ChatServiceError, PatientInfo, RateLimiter
from ai.llm.client import LLMClient, TextFn
from core.db import utcnow
from core.errors import AppError
from modules.chatbot.bookings import BookingGateway
from modules.chatbot.hospitals import HospitalGateway
from modules.chatbot.models import ChatMessage, ChatSession
from modules.chatbot.schemas import MessageOut, SessionDetail, SessionOut
from modules.chatbot.store import DbSessionStore
from modules.hospital.models import Hospital
from modules.patient import service as patient_service

_limiter = RateLimiter()


@lru_cache
def get_llm() -> ChatLLM:
    """FastAPI 의존성. 테스트는 app.dependency_overrides로 가짜 LLM을 넣는다."""
    return LLMClient.from_settings()


def get_limiter() -> RateLimiter:
    return _limiter


class DbRateLimiter(RateLimiter):
    """저장된 내 질문(chat_messages role=user) 수로 분·일 상한을 본 뒤, 메모리 제한(`inner`)도 거친다.
    상한 값은 `inner`의 per_minute·per_day를 그대로 쓴다 (한 곳에서). LLM 실패로 저장되지 않은 질문은 메모리 쪽이 센다."""

    def __init__(self, db: Session, inner: RateLimiter):
        self.db, self.inner = db, inner
        self.per_minute, self.per_day = inner.per_minute, inner.per_day

    def _count_since(self, pid: uuid.UUID, since: datetime) -> tuple[int, datetime | None]:
        n, first = self.db.execute(
            select(func.count(), func.min(ChatMessage.created_at))
            .join(ChatSession, ChatSession.id == ChatMessage.session_id)
            .where(ChatSession.patient_id == pid, ChatMessage.role == "user", ChatMessage.created_at > since)
        ).one()
        return n or 0, first

    def check(self, key: str, now: datetime) -> None:
        try:
            pid = uuid.UUID(key)
        except ValueError:
            pid = None
        if pid is not None:
            for window, limit, name, msg in ((timedelta(minutes=1), self.per_minute, "minute", "요청이 너무 많습니다"),
                                             (timedelta(days=1), self.per_day, "day", "오늘 사용 한도를 넘었습니다")):
                n, first = self._count_since(pid, now - window)
                if n >= limit:
                    if first is not None and first.tzinfo is None:  # SQLite 테스트는 시간대 없이 돌려줌
                        first = first.replace(tzinfo=timezone.utc)
                    wait = int(((first or now) + window - now).total_seconds()) + 1
                    raise ChatServiceError(429, "rate_limited", msg, {"retry_after": max(1, wait), "limit": name})
        self.inner.check(key, now)


def _service(db: Session, llm: ChatLLM, limiter: RateLimiter) -> ChatService:
    return ChatService(llm, sessions=DbSessionStore(db), bookings=BookingGateway(db), limiter=DbRateLimiter(db, limiter),
                       hospitals=HospitalGateway(db))


def _app_error(e: ChatServiceError) -> AppError:
    return AppError(e.status, e.code, e.message, e.detail)


def ask(db: Session, llm: ChatLLM, limiter: RateLimiter, patient_id: uuid.UUID,
        session_id: uuid.UUID | None, message: str, language: str | None,
        on_progress: ProgressFn | None = None, on_text: TextFn | None = None) -> ChatResponse:
    patient = patient_service.get(db, patient_id)
    info = PatientInfo(str(patient_id), patient.timezone, patient.residency)
    try:
        return _service(db, llm, limiter).ask(info, str(session_id) if session_id else None, message,
                                              language or patient.preferred_lang, on_progress=on_progress,
                                              on_text=on_text)
    except ChatServiceError as e:
        raise _app_error(e) from e


def delete_session(db: Session, patient_id: uuid.UUID, session_id: str) -> None:
    """LLM·호출 제한과 무관 → 저장소만 쓴다."""
    if not DbSessionStore(db).delete(str(patient_id), session_id):
        raise AppError(404, "not_found", "대화를 찾을 수 없습니다")


# ---- 예약 신청 완료 안내 (12/2): 챗봇에서 넘어가 예약 화면에서 신청을 보낸 뒤, 그 대화에 고정 문구 한 줄을 남긴다.
# - 글은 서버가 만든다 (환자가 보낸 글을 assistant 글로 저장하지 않음 → 대화 기록에 임의 문장을 끼워 넣을 수 없음)
# - 방금(10분 안) 보낸 내 확인 대기 요청이 있을 때만. AI 생성이 아니라서 refused=True (화면에 'AI 생성' 표시 없음)
# - 같은 안내가 이미 있으면 다시 넣지 않고 그 글을 돌려줌
SENT_NOTE_WINDOW = timedelta(minutes=10)
SENT_NOTE = {
    "ko": "예약 신청을 보냈어요: {hospital} · {when} (한국 시간)\n병원이 확정하거나 다른 시간을 제안하면 알림으로 알려 드려요. 진행 상황은 예약 관리에서 볼 수 있어요.",
    "en": "Your booking request was sent: {hospital} · {when} (Korea time)\nWe'll notify you when the hospital confirms or proposes another time. You can follow it in My bookings.",
    "ja": "予約申請を送信しました：{hospital} · {when}（韓国時間）\n病院が確定または別の時間を提案したら通知でお知らせします。進行状況は予約管理で確認できます。",
    "vi": "Đã gửi yêu cầu đặt lịch: {hospital} · {when} (giờ Hàn Quốc)\nKhi bệnh viện xác nhận hoặc đề xuất giờ khác, chúng tôi sẽ thông báo cho bạn. Bạn có thể theo dõi trong Quản lý đặt lịch.",
    "zh-CN": "预约申请已提交：{hospital} · {when}（韩国时间）\n医院确认或提出其他时间时，我们会通知您。可在预约管理中查看进度。",
    "zh-TW": "預約申請已送出：{hospital} · {when}（韓國時間）\n醫院確認或提出其他時間時，我們會通知您。可在預約管理中查看進度。",
}


_SENT_NOTE_HEADS = tuple(t.split("{hospital}")[0] for t in SENT_NOTE.values())  # "예약 신청을 보냈어요: " 등 6개 언어


def _message_out(m: ChatMessage) -> MessageOut:
    """저장된 글 → 응답. 새 칸 없이 종류를 알아냄: 고정 문구(refused)이고 완료 안내 머리말로 시작하면 booking_sent."""
    out = MessageOut.model_validate(m, from_attributes=True)
    if m.role == "assistant" and m.refused and m.content.startswith(_SENT_NOTE_HEADS):
        out.kind = "booking_sent"
    return out


def note_booking_sent(db: Session, patient_id: uuid.UUID, session_id: str, language: str | None = None) -> MessageOut:
    try:
        sid = uuid.UUID(session_id)
    except ValueError:
        sid = None
    s = sid and db.scalar(select(ChatSession).where(ChatSession.id == sid, ChatSession.patient_id == patient_id))
    if not s:
        raise AppError(404, "not_found", "대화를 찾을 수 없습니다")
    row = BookingGateway(db).latest_sent(str(patient_id), utcnow() - SENT_NOTE_WINDOW)
    if row is None:
        raise AppError(404, "not_found", "방금 보낸 예약 요청이 없습니다")
    lang = language if language in SENT_NOTE else s.lang if s.lang in SENT_NOTE else "en"
    h = db.get(Hospital, row["hospital_id"])
    name = (h.name_ko if lang == "ko" else h.name_en or h.name_ko) if h else str(row["hospital_id"])
    text = SENT_NOTE[lang].format(hospital=name, when=(row["preferred"] or [""])[0])
    old = db.scalar(select(ChatMessage).where(ChatMessage.session_id == s.id, ChatMessage.content == text))
    if old is None:
        old = ChatMessage(session_id=s.id, role="assistant", content=text, refused=True, created_at=utcnow())
        db.add(old)
        s.last_message_at = utcnow()
        db.commit()
    return _message_out(old)


# ---- 7e: 지난 대화 (내 것만, 최근 순). 카드는 저장하지 않아 글만 돌려준다 (결정 5)
LIST_LIMIT_MAX = MAX_SESSIONS_PER_PATIENT  # 목록 최대 = 계정당 대화 수 상한. router의 Query(le=)도 이 값 (한 곳에서)


def list_sessions(db: Session, patient_id: uuid.UUID, limit: int) -> list[SessionOut]:
    rows = db.scalars(
        select(ChatSession).where(ChatSession.patient_id == patient_id)
        .order_by(ChatSession.last_message_at.desc()).limit(min(limit, LIST_LIMIT_MAX))
    ).all()
    return [SessionOut.model_validate(r, from_attributes=True) for r in rows]


def get_session(db: Session, patient_id: uuid.UUID, session_id: str) -> SessionDetail:
    try:
        sid = uuid.UUID(session_id)
    except ValueError:
        sid = None
    s = sid and db.scalar(select(ChatSession).where(ChatSession.id == sid, ChatSession.patient_id == patient_id))
    if not s:
        raise AppError(404, "not_found", "대화를 찾을 수 없습니다")
    msgs = db.scalars(select(ChatMessage).where(ChatMessage.session_id == s.id).order_by(ChatMessage.id)).all()
    return SessionDetail(
        **SessionOut.model_validate(s, from_attributes=True).model_dump(),
        messages=[_message_out(m) for m in msgs],
    )
