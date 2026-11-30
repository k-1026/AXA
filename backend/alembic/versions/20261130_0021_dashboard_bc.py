"""대시보드 B·C 묶음: 상세 버튼·관심 진료항목 기록, 홍보 링크·수기 예약·만족도 표

Revision ID: 0021
Revises: 0020
Create Date: 2026-11-30

- page_events: type에 click(상세 버튼)·interest(관심 진료항목) 추가, target 칸(NULL 대신 '') — 유일 제약에 target 포함
- promo_links: 병원 홍보 링크 (이번엔 저장만, 방문 연결은 추후)
- manual_bookings: 병원이 직접 넣는 예약 (전에는 브라우저에만)
- satisfaction: 방문 뒤 만족도 (별점 + 선택형 칩, 병원 내부용)
- Supabase에서는 새 표 RLS만 켬 (정책 없음 = 서버만). docs/대시보드-BC-설계-2026-11-30.md
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0021"
down_revision: str | Sequence[str] | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BIGID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
UUID = sa.Uuid()
JSONT = sa.JSON().with_variant(JSONB(), "postgresql")


def upgrade() -> None:
    with op.batch_alter_table("page_events") as b:
        b.add_column(sa.Column("target", sa.String(40), nullable=False, server_default=""))
        b.drop_constraint("ck_page_events_type", type_="check")
        b.create_check_constraint("ck_page_events_type", "type IN ('view', 'click', 'interest')")
        b.drop_constraint("uq_page_events_once_a_day", type_="unique")
        b.create_unique_constraint("uq_page_events_once_a_day", ["hospital_id", "type", "target", "visitor_key", "day"])

    op.create_table(
        "promo_links",
        sa.Column("id", BIGID, sa.Identity(), primary_key=True),
        sa.Column("tenant_id", UUID,
                  sa.ForeignKey("tenants.id", name="fk_promo_links_tenant_id_tenants", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(30), nullable=False),
        sa.Column("code", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("disabled_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("code", name="uq_promo_links_code"),
    )
    op.create_index("ix_promo_links_tenant", "promo_links", ["tenant_id"])

    op.create_table(
        "manual_bookings",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("tenant_id", UUID,
                  sa.ForeignKey("tenants.id", name="fk_manual_bookings_tenant_id_tenants", ondelete="CASCADE"), nullable=False),
        sa.Column("slot", sa.DateTime(timezone=True), nullable=False),
        sa.Column("name", sa.String(40), nullable=False),
        sa.Column("treatment", sa.String(60), nullable=False, server_default=""),
        sa.Column("memo", sa.String(500), nullable=False, server_default=""),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('confirmed', 'visited', 'no_show', 'cancelled')", name="ck_manual_bookings_status"),
    )
    op.create_index("ix_manual_bookings_tenant_slot", "manual_bookings", ["tenant_id", "slot"])

    op.create_table(
        "satisfaction",
        sa.Column("id", BIGID, sa.Identity(), primary_key=True),
        sa.Column("request_id", UUID,
                  sa.ForeignKey("booking_requests.id", name="fk_satisfaction_request_id_booking_requests", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("score", sa.SmallInteger(), nullable=False),
        sa.Column("tags", JSONT, nullable=False, server_default=sa.text("'[]'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("score BETWEEN 1 AND 5", name="ck_satisfaction_score"),
        sa.UniqueConstraint("request_id", name="uq_satisfaction_request_id"),
    )
    if op.get_bind().dialect.name == "postgresql":
        for table in ("promo_links", "manual_bookings", "satisfaction"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("satisfaction")
    op.drop_index("ix_manual_bookings_tenant_slot", table_name="manual_bookings")
    op.drop_table("manual_bookings")
    op.drop_index("ix_promo_links_tenant", table_name="promo_links")
    op.drop_table("promo_links")
    op.execute("DELETE FROM page_events WHERE type <> 'view'")  # 되돌리면 click·interest 기록은 버림 (옛 제약에 안 맞음)
    with op.batch_alter_table("page_events") as b:
        b.drop_constraint("uq_page_events_once_a_day", type_="unique")
        b.create_unique_constraint("uq_page_events_once_a_day", ["hospital_id", "type", "visitor_key", "day"])
        b.drop_constraint("ck_page_events_type", type_="check")
        b.create_check_constraint("ck_page_events_type", "type IN ('view')")
        b.drop_column("target")
