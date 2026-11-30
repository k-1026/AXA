"""수기 예약 manual_bookings (11/30 B·C 묶음, 리비전 0021 — docs/대시보드-BC-설계-2026-11-30.md).

- 전화·방문 접수처럼 병원이 직접 넣는 예약. 대시보드 달력에만 보임 (전에는 브라우저 localStorage)
- 플랫폼 예약 요청(booking_requests)과 따로: 환자 계정·동의·번역·알림·수수료와 섞이지 않음 → KPI·매출에 안 들어감
- 이름 칸은 "실명 대신 이니셜·호칭" (화면 안내), 연락처 칸 없음
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from core.db import Base, utcnow

MANUAL_STATUSES = ("confirmed", "visited", "no_show", "cancelled")


class ManualBooking(Base):
    __tablename__ = "manual_bookings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"))
    slot: Mapped[datetime]  # 예약 시각 (UTC)
    name: Mapped[str] = mapped_column(String(40))
    treatment: Mapped[str] = mapped_column(String(60), default="", server_default="")  # 자유 글
    memo: Mapped[str] = mapped_column(String(500), default="", server_default="")
    status: Mapped[str] = mapped_column(String(10), default="confirmed")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    __table_args__ = (
        CheckConstraint("status IN ('confirmed', 'visited', 'no_show', 'cancelled')", name="status"),
        Index("ix_manual_bookings_tenant_slot", "tenant_id", "slot"),
    )
