"""방문 뒤 만족도 satisfaction (11/30 B·C 묶음, 리비전 0021 — docs/대시보드-BC-설계-2026-11-30.md).

- 배민처럼 별점(1~5, 필수) → 선택형 칩(건너뛰어도 됨). 글은 받지 않음 (사용자 11/30)
- **병원 내부용**: 환자 화면·공개 API에 점수를 내보내지 않음 (의료법 제56조 제2항 제2호 유형, compliance.md)
- 요청서당 1번 (`visited`·`paid`). 요청서가 지워지면 같이 지움 (CASCADE)
- 칩 코드는 같은 것을 쓰고, 별점 4~5면 "좋았던 점", 1~3이면 "아쉬운 점"으로 읽음
"""

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Identity, Integer, JSON, SmallInteger
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.db import Base, utcnow

BigIntId = BigInteger().with_variant(Integer(), "sqlite")
JsonType = JSON().with_variant(JSONB(), "postgresql")
SAT_TAGS = ("kind", "explain", "interpreter", "wait", "price", "facility", "aftercare")


class Satisfaction(Base):
    __tablename__ = "satisfaction"

    id: Mapped[int] = mapped_column(BigIntId, Identity(), primary_key=True)
    request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("booking_requests.id", ondelete="CASCADE"), unique=True)
    score: Mapped[int] = mapped_column(SmallInteger)
    tags: Mapped[list] = mapped_column(JsonType, default=list)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    __table_args__ = (CheckConstraint("score BETWEEN 1 AND 5", name="score"),)
