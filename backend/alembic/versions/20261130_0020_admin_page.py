"""관리자 페이지: 입점 승인 상태·회원 등급, 사이트 방문 기록, 관리자 변경 기록

Revision ID: 0020
Revises: 0019
Create Date: 2026-11-30

- tenants: status(pending/approved/rejected/suspended, 기존 병원은 approved) · reject_reason · reviewed_at
  · plan(basic/premium, 기존 basic) · requested_plan · premium_start · premium_end · premium_paid
- staff_users.last_login_at: '오늘 접속자'의 병원 직원 수
- site_visits: 사이트 방문 (page_events와 같은 규칙 — 개인정보 없음, 같은 방문자·같은 한국 날짜는 한 줄)
- admin_logs: 관리자가 바꾼 것(승인·반려·변경·메모). Supabase에서는 새 표 RLS만 켬 (정책 없음 = 서버만)
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020"
down_revision: str | Sequence[str] | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BIGID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
UUID = sa.Uuid()


def upgrade() -> None:
    with op.batch_alter_table("tenants") as b:
        b.add_column(sa.Column("status", sa.String(10), nullable=False, server_default="approved"))
        b.add_column(sa.Column("reject_reason", sa.String(20)))
        b.add_column(sa.Column("reviewed_at", sa.DateTime(timezone=True)))
        b.add_column(sa.Column("plan", sa.String(10), nullable=False, server_default="basic"))
        b.add_column(sa.Column("requested_plan", sa.String(10)))
        b.add_column(sa.Column("premium_start", sa.Date()))
        b.add_column(sa.Column("premium_end", sa.Date()))
        b.add_column(sa.Column("premium_paid", sa.Boolean(), nullable=False, server_default=sa.false()))
        b.create_check_constraint("ck_tenants_status", "status IN ('pending', 'approved', 'rejected', 'suspended')")
        b.create_check_constraint("ck_tenants_plan", "plan IN ('basic', 'premium')")
    with op.batch_alter_table("staff_users") as b:
        b.add_column(sa.Column("last_login_at", sa.DateTime(timezone=True)))

    op.create_table(
        "site_visits",
        sa.Column("id", BIGID, sa.Identity(), primary_key=True),
        sa.Column("visitor_key", sa.String(64), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("visitor_key", "day", name="uq_site_visits_once_a_day"),
    )
    op.create_index("ix_site_visits_day", "site_visits", ["day"])

    op.create_table(
        "admin_logs",
        sa.Column("id", BIGID, sa.Identity(), primary_key=True),
        sa.Column("tenant_id", UUID,
                  sa.ForeignKey("tenants.id", name="fk_admin_logs_tenant_id_tenants", ondelete="CASCADE"), nullable=False),
        sa.Column("action", sa.String(10), nullable=False),
        sa.Column("detail", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("action IN ('approve', 'reject', 'update', 'memo')", name="ck_admin_logs_action"),
    )
    op.create_index("ix_admin_logs_tenant", "admin_logs", ["tenant_id", "created_at"])
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE site_visits ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE admin_logs ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_admin_logs_tenant", table_name="admin_logs")
    op.drop_table("admin_logs")
    op.drop_index("ix_site_visits_day", table_name="site_visits")
    op.drop_table("site_visits")
    with op.batch_alter_table("staff_users") as b:
        b.drop_column("last_login_at")
    with op.batch_alter_table("tenants") as b:
        b.drop_constraint("ck_tenants_plan", type_="check")
        b.drop_constraint("ck_tenants_status", type_="check")
        for col in ("premium_paid", "premium_end", "premium_start", "requested_plan", "plan", "reviewed_at",
                    "reject_reason", "status"):
            b.drop_column(col)
