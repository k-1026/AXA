"""번역 다시 시도 기록 translation_attempts (agent 모듈, A 작성, 11/30).

- 나중에 다시 번역(`translate.retry_missing`)이 또 실패한 글만 한 줄 → 글마다 `MAX_RETRIES`번까지, `RETRY_GAP` 간격으로
  (전에는 횟수 기록이 없어 계속 실패하는 글이 30일 동안 대시보드·1시간 작업에서 LLM을 계속 불렀음)
- source = 글이 있는 표 이름, row_id = 그 표의 id를 글자로 (uuid·숫자 둘 다). 글 내용·개인정보는 저장하지 않음
- 번역에 성공하면 줄을 지우고, `RETRY_DAYS`(30일) 지난 줄도 지움
"""

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, Identity, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from core.db import Base, utcnow

BigIntId = BigInteger().with_variant(Integer(), "sqlite")
SOURCES = ("booking_requests", "booking_questions", "replies", "aftercare_messages")


class TranslationAttempt(Base):
    __tablename__ = "translation_attempts"

    id: Mapped[int] = mapped_column(BigIntId, Identity(), primary_key=True)
    source: Mapped[str] = mapped_column(String(20))
    row_id: Mapped[str] = mapped_column(String(36))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_tried_at: Mapped[datetime] = mapped_column(default=utcnow)

    __table_args__ = (
        CheckConstraint(f"source IN ({', '.join(repr(s) for s in SOURCES)})", name="source"),
        UniqueConstraint("source", "row_id"),
    )
