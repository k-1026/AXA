"""병원 홍보 링크 표 promo_links 삭제

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-03

- 대시보드 '유입·관심' 탭을 없애면서(12/3) 홍보 링크 화면·API(/tenant/promo-links)도 지움 → 표도 지움
- 되돌리면 빈 표만 다시 만듦 (지운 링크는 돌아오지 않음)
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0023"
down_revision: str | Sequence[str] | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BIGID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.drop_index("ix_promo_links_tenant", table_name="promo_links")
    op.drop_table("promo_links")


def downgrade() -> None:
    op.create_table(
        "promo_links",
        sa.Column("id", BIGID, sa.Identity(), primary_key=True),
        sa.Column("tenant_id", sa.Uuid(),
                  sa.ForeignKey("tenants.id", name="fk_promo_links_tenant_id_tenants", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(30), nullable=False),
        sa.Column("code", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("disabled_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("code", name="uq_promo_links_code"),
    )
    op.create_index("ix_promo_links_tenant", "promo_links", ["tenant_id"])
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE promo_links ENABLE ROW LEVEL SECURITY")
