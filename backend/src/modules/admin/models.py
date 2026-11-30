"""관리자 변경 기록 (11/30, 리비전 0020). 입점 승인·반려, 등급·기간·상태 변경, 메모를 한 줄씩 남김.

- 관리자는 `.env`의 계정 하나 (core/config.py `admin_email`) → 누가 했는지 칸은 두지 않음
- 병원 계정이 지워지면 그 병원 기록도 같이 지움 (CASCADE)
"""

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Identity, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from core.db import Base, utcnow

BigIntId = BigInteger().with_variant(Integer(), "sqlite")
ACTIONS = ("approve", "reject", "update", "memo")


class AdminLog(Base):
    __tablename__ = "admin_logs"

    id: Mapped[int] = mapped_column(BigIntId, Identity(), primary_key=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"))
    action: Mapped[str] = mapped_column(String(10))
    detail: Mapped[str | None] = mapped_column(Text)  # 바뀐 값 요약 또는 메모 (개인정보 X)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    __table_args__ = (
        CheckConstraint("action IN (" + ", ".join(f"'{x}'" for x in ACTIONS) + ")", name="action"),
        Index("ix_admin_logs_tenant", "tenant_id", "created_at"),
    )
