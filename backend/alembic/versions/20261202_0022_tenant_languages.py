"""병원 응대·통역 언어: tenants.direct_languages · interpret_languages

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-02

- 병원이 대시보드 '마이 병원'에서 고른 언어 코드를 쉼표로 이어 저장 (NULL = 아직 입력 안 함)
- 전에는 브라우저(localStorage)에만 있어 다른 기기의 환자 화면·챗봇에 닿지 않았음
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0022"
down_revision: str | Sequence[str] | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("tenants") as b:
        b.add_column(sa.Column("direct_languages", sa.String(80), nullable=True))
        b.add_column(sa.Column("interpret_languages", sa.String(80), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("tenants") as b:
        b.drop_column("interpret_languages")
        b.drop_column("direct_languages")
