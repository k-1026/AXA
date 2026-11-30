"""병원 상세 페이지 조회 기록 page_events (A, 11/27). 병원 대시보드 "상세페이지 방문자" 숫자의 근거.

- 개인정보 없음: 환자 id·IP·기기 정보를 저장하지 않음. 로그인 여부와 무관
- visitor_key = 브라우저가 만든 무작위 값, **하루마다 바뀜** (docs/dashboard-integration.md page_events)
- 같은 방문자·같은 병원·같은 날(한국 날짜)은 한 줄만 → 줄 수 = 날마다 다른 방문자 수의 합
"""

from datetime import date, datetime

from sqlalchemy import BigInteger, CheckConstraint, Date, ForeignKey, Identity, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from core.db import Base, utcnow

BigIntId = BigInteger().with_variant(Integer(), "sqlite")
EVENT_TYPES = ("view", "click", "interest")  # 조회 · 상세 버튼 · 관심 진료항목 (11/30 B·C 묶음, 리비전 0021)
CLICK_TARGETS = ("reserve", "consult", "call", "homepage", "instagram", "email")  # 상세 페이지에 있는 버튼만


class PageEvent(Base):
    __tablename__ = "page_events"

    id: Mapped[int] = mapped_column(BigIntId, Identity(), primary_key=True)
    hospital_id: Mapped[int] = mapped_column(BigIntId, ForeignKey("hospitals.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(20), default="view")
    target: Mapped[str] = mapped_column(String(40), default="", server_default="")  # click=버튼 코드, interest=진료항목 코드, view=""
    visitor_key: Mapped[str] = mapped_column(String(64))
    day: Mapped[date] = mapped_column(Date)  # 한국 날짜
    lang: Mapped[str | None] = mapped_column(String(8))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    __table_args__ = (
        CheckConstraint("type IN ('view', 'click', 'interest')", name="type"),
        # 같은 방문자·같은 날 같은 종류·같은 대상은 한 줄 (target은 NULL 대신 '' — Postgres 유일 제약은 NULL끼리 겹치지 않음)
        UniqueConstraint("hospital_id", "type", "target", "visitor_key", "day", name="uq_page_events_once_a_day"),
        Index("ix_page_events_hospital_day", "hospital_id", "day"),
    )


class SiteVisit(Base):
    """사이트 방문 (관리자 페이지 '오늘 접속자', 11/30 리비전 0020). page_events와 같은 규칙: 개인정보 없음,
    visitor_key는 브라우저 무작위 값(하루마다 바뀜), 같은 방문자·같은 한국 날짜는 한 줄 → 줄 수 = 그날 방문자 수"""

    __tablename__ = "site_visits"

    id: Mapped[int] = mapped_column(BigIntId, Identity(), primary_key=True)
    visitor_key: Mapped[str] = mapped_column(String(64))
    day: Mapped[date] = mapped_column(Date)  # 한국 날짜
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    __table_args__ = (UniqueConstraint("visitor_key", "day", name="uq_site_visits_once_a_day"),
                      Index("ix_site_visits_day", "day"))
