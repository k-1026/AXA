"""병원 홍보 링크 promo_links (11/30 B·C 묶음, 리비전 0021 — docs/대시보드-BC-설계-2026-11-30.md).

- 병원이 인스타그램·블로그·유치업체 등에 붙일 링크 `/hospitals/{병원}?ch={code}`. 코드는 서버가 만듦
- **이번엔 저장만** (만들기·목록·끄기). 링크로 들어온 방문·상담을 세는 것은 추후 (사용자 11/30)
- 병원 계정이 지워지면 같이 지움 (CASCADE)
"""

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, Identity, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from core.db import Base, utcnow

BigIntId = BigInteger().with_variant(Integer(), "sqlite")
PROMO_MAX_ACTIVE = 20  # 병원당 켜진 링크 수


class PromoLink(Base):
    __tablename__ = "promo_links"

    id: Mapped[int] = mapped_column(BigIntId, Identity(), primary_key=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(30))  # 병원이 붙인 이름 (예: 인스타그램)
    code: Mapped[str] = mapped_column(String(12), unique=True)  # 소문자·숫자 8자
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    disabled_at: Mapped[datetime | None]  # 끈 시각 (끈 링크도 목록에 남음)

    __table_args__ = (Index("ix_promo_links_tenant", "tenant_id"),)
