"""병원이 대시보드 '마이 병원'에서 직접 고친 병원 정보 (12/3, 리비전 `0024` `tenants.hospital_info`).

- 공공데이터(`hospitals`·`hospital_hours`)는 그대로 두고, 고친 값만 따로 저장해 읽을 때 덮어씀 → [공공데이터 값으로 되돌리기]는 NULL로
- 저장은 묶음 전체(화면의 [저장] 한 번 = 모든 칸). 빈 글자 = 그 칸을 지움
- **입점 승인된 병원의 값만** 환자 화면·챗봇·예약 시간 검사에 씀 (응대·통역 언어와 같은 규칙)
- 다른 모듈은 `hospital_info`·`edited_days`만 부름 (contracts 5절)
"""

import re
from dataclasses import dataclass
from datetime import time

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.tenant.models import Tenant

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_RANGE = re.compile(r"^(\d{2}:\d{2})~(\d{2}:\d{2})$")
_EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class HospitalInfo(BaseModel):
    """마이 병원의 칸 묶음. 글 칸의 빈 글자 = 값 없음(공공데이터 값도 가림)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    addr: str = Field(min_length=1, max_length=200)
    tel: str = Field("", max_length=30)
    email: str = Field("", max_length=100)
    url: str = Field("", max_length=300)
    instagram: str = Field("", max_length=300)
    # 월~일 7칸: ["09:00", "18:00"] 또는 null(휴진)
    hours: list[tuple[str, str] | None] = Field(min_length=7, max_length=7)
    lunch_week: str = Field("", max_length=11)  # "13:00~14:00"
    lunch_sat: str = Field("", max_length=11)
    rcv_week: str = Field("", max_length=20)  # 접수 마감 안내 (글 그대로 보여 줌)
    rcv_sat: str = Field("", max_length=20)
    holiday_closed: bool = False
    parking: int | None = Field(None, ge=0, le=9999)
    parking_fee: bool | None = None  # True 유료 · False 무료 · None 안내 안 함
    parking_note: str = Field("", max_length=120)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        if v and not _EMAIL.match(v):
            raise ValueError("이메일 형식이 아닙니다")
        return v

    @field_validator("url", "instagram")
    @classmethod
    def _link(cls, v: str) -> str:
        # 환자 화면에서 링크(href)로 나감 → http(s)만
        if v and not re.match(r"^https?://", v, re.IGNORECASE):
            raise ValueError("주소는 http:// 또는 https:// 로 시작해야 합니다")
        return v

    @field_validator("lunch_week", "lunch_sat")
    @classmethod
    def _lunch(cls, v: str) -> str:
        if not v:
            return v
        m = _RANGE.match(v)
        if not m or not _HHMM.match(m[1]) or not _HHMM.match(m[2]) or m[1] >= m[2]:
            raise ValueError('점심시간은 "13:00~14:00" 형식이어야 합니다')
        return v

    @model_validator(mode="after")
    def _hours(self):
        for d in self.hours:
            if d is not None and not (_HHMM.match(d[0]) and _HHMM.match(d[1]) and d[0] < d[1]):
                raise ValueError("진료시간은 HH:MM 이고 시작이 끝보다 빨라야 합니다")
        return self


@dataclass(frozen=True)
class DayRow:
    """`HospitalHours` 한 줄과 같은 이름의 칸 (진료시간을 읽는 코드가 그대로 쓰게)."""

    day: str
    state: str  # open / closed
    open_time: time | None = None
    close_time: time | None = None
    lunch_start: time | None = None
    lunch_end: time | None = None


def _t(s: str) -> time:
    return time(int(s[:2]), int(s[3:5]))


def days_from_info(info: dict) -> dict[str, DayRow]:
    """저장된 묶음 → 요일별 진료시간. 점심은 평일 = lunch_week, 토 = lunch_sat, 일 = 없음."""
    out: dict[str, DayRow] = {}
    for i, day in enumerate(DAYS):
        d = (info.get("hours") or [None] * 7)[i]
        if not d:
            out[day] = DayRow(day, "closed")
            continue
        m = _RANGE.match(info.get("lunch_week" if i < 5 else "lunch_sat") or "") if i < 6 else None
        out[day] = DayRow(day, "open", _t(d[0]), _t(d[1]), _t(m[1]) if m else None, _t(m[2]) if m else None)
    return out


def hospital_info(db: Session, hospital_id: int) -> dict | None:
    """그 병원(입점 승인)이 고친 병원 정보. 고친 적 없으면 None."""
    return db.scalar(select(Tenant.hospital_info).where(Tenant.hospital_id == hospital_id, Tenant.status == "approved"))


def edited_days(db: Session, hospital_id: int) -> dict[str, DayRow] | None:
    """병원이 고친 진료시간 (요일 → DayRow). None이면 호출한 쪽이 공공데이터(`hospital_hours`)를 씀."""
    info = hospital_info(db, hospital_id)
    return days_from_info(info) if info else None
