import uuid
from datetime import datetime

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class BookingOut(BaseModel):
    """병원·환자 공통 요청서 응답. 값은 코드로 (문장은 프론트)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    hospital_id: int
    status: str
    lang: str
    nationality: str
    contact_method: str
    preferred_slots: list[str]
    department_code: str
    treatment: str | None
    visa_needed: bool
    message_original: str | None
    message_translated: str | None
    channel: str
    confirmed_slot: datetime | None
    paid_amount: int | None = None  # 결제 확인(paid) 금액, 원·부가세 제외
    paid_method: str | None = None  # card · cash · transfer · other
    created_at: datetime


class StaffAction(BaseModel):
    """confirm·propose는 시간(slot, UTC)을 받음. 확정할 때 이미 제안한 시간이 있으면 생략 가능.
    reject는 사유 코드(reason, 선택): fully_booked · not_offered · needs_consult · other (contracts 2절)
    paid(결제 확인)는 금액(amount, 원·부가세 제외)·수단(method: card · cash · transfer · other) 필수 (11/27)"""

    slot: AwareDatetime | None = None  # 시간대 필수 (없으면 422, 전엔 저장할 때 500 — 11/30 코드 검증)
    reason: str | None = None
    amount: int | None = None
    method: str | None = None


class ReplyIn(BaseModel):
    """병원 직원 상담 답장 (한국어). 확인 창에서 보내기 = 승인 → 바로 발송"""

    text: str = Field(min_length=1, max_length=2000)
    ai_draft: bool = False  # AI 초안(POST .../reply-draft)에서 시작한 글이면 True — 직원이 고쳐 보내도 표시를 남김 (12/1)


class ReplyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    text_ko: str
    text_translated: str | None  # 번역 연결 전이면 비어 있음
    sent_at: datetime
    ai_draft: bool = False  # AI 초안에서 시작해 직원이 확인·발송한 답장 (12/1)


class ReplyDraftOut(BaseModel):
    """AI 답장 초안 (저장하지 않음). 직원이 고쳐 POST .../replies {text, ai_draft: true}로 보냄 (12/1)"""

    text: str
    ai_draft: bool = True


class TenantBookingOut(BookingOut):
    """병원용 응답: 요청서 + 보낸 답장 (대시보드 상담 채팅·안 읽음 표시용)"""

    replies: list[ReplyOut] = []
    # 방문 전 환자 질문 [{text_original, text_translated(한국어), created_at}] — A 추가 (결정 32, B 확인)
    questions: list[dict] = []
    # 번역(해외 LLM) 동의가 있는지 — 번역이 비어 있을 때 "동의 없음"과 "번역 실패(다시 시도)"를 구분 (11/27)
    translation_allowed: bool = False
