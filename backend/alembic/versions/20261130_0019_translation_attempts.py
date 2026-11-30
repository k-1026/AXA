"""번역 다시 시도 기록 translation_attempts

Revision ID: 0019
Revises: 0018
Create Date: 2026-11-30

- 나중에 다시 번역(retry_missing)이 또 실패한 글을 글마다 한 줄 → 3번 실패하면 그만, 같은 글은 10분에 한 번만
  (전에는 계속 실패하는 글이 30일 동안 대시보드(1분마다)·1시간 작업에서 LLM을 계속 불렀음)
- source = 글이 있는 표 이름, row_id = 그 표의 id(글자). 글 내용·개인정보 없음. 성공하면 줄을 지우고 30일 지난 줄도 지움
- 모델: backend/src/modules/agent/models.py `TranslationAttempt`. Supabase에서는 RLS만 켬 (정책 없음 = 서버만 읽고 씀)
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: str | Sequence[str] | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BIGID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "translation_attempts",
        sa.Column("id", BIGID, sa.Identity(), primary_key=True),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("row_id", sa.String(36), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_tried_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "source IN ('booking_requests', 'booking_questions', 'replies', 'aftercare_messages')",
            name="ck_translation_attempts_source",
        ),
        sa.UniqueConstraint("source", "row_id", name="uq_translation_attempts_source"),
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE translation_attempts ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("translation_attempts")
