"""병원이 고친 병원 정보: tenants.hospital_info · hospital_info_at

Revision ID: 0024
Revises: 0023
Create Date: 2026-12-03

- 대시보드 '마이 병원'의 주소·연락처·진료시간·주차 묶음 (JSON, NULL = 고친 적 없음 → 공공데이터 값 그대로)
- 전에는 브라우저(localStorage)에만 있어 다른 기기의 환자 화면·챗봇·예약 시간 검사에 닿지 않았음
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0024"
down_revision: str | Sequence[str] | None = "0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("tenants") as b:
        b.add_column(sa.Column("hospital_info", sa.JSON(), nullable=True))
        b.add_column(sa.Column("hospital_info_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("tenants") as b:
        b.drop_column("hospital_info_at")
        b.drop_column("hospital_info")
