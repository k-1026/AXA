"""환자 쪽 예약 요청 입력·응답 (A). docs/backend-contracts.md 6절 `BookingCreate`."""

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from modules.booking.models import CANCEL_REASONS
from modules.booking.schemas import BookingOut
from modules.consent.schemas import ConsentIn
from modules.hospital.treatments import TREATMENTS_BY_DEPT
from modules.satisfaction.models import SAT_TAGS

Lang = Literal["ko", "en", "zh-TW", "zh-CN", "vi", "ja"]


class BookingCreate(BaseModel):
    """환자가 고른 병원 1곳에 보내는 예약 요청. 확정은 병원 직원만 (상태는 항상 pending으로 시작)."""

    department_code: str = Field(min_length=1, max_length=30)
    preferred_slots: list[datetime] = Field(min_length=1, max_length=3)  # 희망 일시 (시간대 포함, UTC로 저장)
    patient_timezone: str = Field(min_length=1, max_length=64)  # IANA (예 Asia/Taipei), 화면 표시용
    lang: Lang
    nationality: str = Field(pattern=r"^[A-Z]{2}$")  # ISO 3166-1 alpha-2
    contact_method: str = Field(min_length=1, max_length=20)
    visa_needed: bool = False
    treatment: str | None = Field(default=None, max_length=60)  # 관심 진료항목 코드 — 그 진료과 목록 안에서만 (11/30)
    message: str | None = Field(default=None, max_length=2000)  # 자유 입력 원문 (번역은 나중에)
    health_info: str | None = Field(default=None, max_length=2000)  # 있으면 health 동의 필수
    # 체류 형태: 국내 거주 외국인은 유치 대상이 아님 (의료법 제27조 제3항 제2호) → short_term만 받음
    residency: Literal["short_term"]
    consents: list[ConsentIn] = Field(default_factory=list, max_length=4)

    @field_validator("preferred_slots")
    @classmethod
    def _future_aware(cls, v: list[datetime]) -> list[datetime]:
        now = datetime.now(timezone.utc)
        for s in v:
            if s.tzinfo is None:
                raise ValueError("희망 일시에 시간대가 필요합니다")
            if s <= now:
                raise ValueError("희망 일시는 지금 이후여야 합니다")
        return [s.astimezone(timezone.utc) for s in v]

    @model_validator(mode="after")
    def _treatment_in_department(self):
        if self.treatment is not None and self.treatment not in TREATMENTS_BY_DEPT.get(self.department_code, ()):
            raise ValueError("진료항목이 진료과 목록에 없습니다")
        return self


class CancelIn(BaseModel):
    reason: Literal[CANCEL_REASONS] | None = None  # type: ignore[valid-type]


class ReplyOut(BaseModel):
    """직원이 승인해 보낸 답장만 (sent_at 있음). 초안·AI 초안 표시는 환자에게 안 보임."""

    text_ko: str
    text_translated: str | None
    sent_at: datetime


class QuestionOut(BaseModel):
    """방문 전 환자 질문 (결정 32). 환자 화면은 원문, 병원 화면은 번역(없으면 원문)."""

    text_original: str
    text_translated: str | None = None
    created_at: datetime


class QuestionIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)

    @field_validator("text")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("빈 질문은 보낼 수 없습니다")
        return v.strip()


class PatientBookingOut(BookingOut):
    replies: list[ReplyOut] = []
    # 거절됐으면 병원이 고른 사유 코드 (fully_booked·not_offered·needs_consult·other, 없으면 None). 문장은 프론트 i18n
    reject_reason: str | None = None
    questions: list[QuestionOut] = []  # 방문 전 내가 보낸 질문 (보낸 순, 결정 32)
    satisfaction_done: bool = False  # 방문 뒤 만족도를 냈는지만 (점수는 병원 내부용이라 안 돌려줌, 11/30)


SatTag = Literal["kind", "explain", "interpreter", "wait", "price", "facility", "aftercare"]  # = satisfaction.models.SAT_TAGS


class SatisfactionIn(BaseModel):
    """방문 뒤 만족도 (11/30): 별점 필수, 칩은 선택 (별점 4~5 = 좋았던 점, 1~3 = 아쉬운 점). 글은 받지 않음."""

    score: int = Field(ge=1, le=5)
    tags: list[SatTag] = Field(default_factory=list, max_length=len(SAT_TAGS))

    @field_validator("tags")
    @classmethod
    def _once(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(v))  # 같은 칩 두 번은 한 번으로 (순서 유지)
