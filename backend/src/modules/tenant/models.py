"""병원 계정 (B). docs/backend-plan.md 4-2절, docs/backend-db-schema.md.

- `tenants`: 입점 병원 1곳 = 1행. **등록 외국인환자 유치의료기관만** 상담 요청을 받음 (`requests_enabled`)
- `staff_users`: 병원 직원. 직원 API는 토큰의 `tenant_id`로만 조회 (core/security.py `current_staff`)
- `hospital_id` → `hospitals.id` FK (A, 리비전 `0007`). 병원 행은 지우지 않으므로(폐업은 `status_verdict`) 삭제 동작 없음
- 관리자 페이지 (11/30, 리비전 `0020`): 입점 승인 상태 `status` · 회원 등급 `plan` · 프리미엄 기간·연회비 확인.
  새 입점 신청은 `pending`(상담 요청 못 받음) → 관리자가 승인하면 `approved`. 기존 병원은 `approved`
"""

import uuid
from datetime import date, datetime

from sqlalchemy import JSON, BigInteger, Boolean, CheckConstraint, Date, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from core.db import Base, utcnow

STAFF_ROLES = ("owner", "staff")
TENANT_STATUSES = ("pending", "approved", "rejected", "suspended")  # 입점 신청 대기 · 승인 · 반려 · 일시정지
# 응대·통역 언어 (12/2, 리비전 0022): 병원이 대시보드 '마이 병원'에서 고르는 언어 코드
LANG_CODES = ("ko", "en", "zh-CN", "zh-TW", "ja", "vi", "ru", "mn", "th")
PLANS = ("basic", "premium")  # 요금안 v4: 기본 0원 + 13% / 프리미엄 연 180만 원 + 8%


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    hospital_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("hospitals.id"))
    display_name: Mapped[str] = mapped_column(String(100))  # hospitals가 생기기 전까지 대시보드 표시용
    registration_no: Mapped[str | None] = mapped_column(String(40))  # 외국인환자 유치의료기관 등록번호
    requests_enabled: Mapped[bool] = mapped_column(Boolean, default=False)  # 등록 기관만 True
    aftercare_enabled: Mapped[bool] = mapped_column(Boolean, default=False)  # 사후관리 지원 여부 (환자 필터·요금)
    joined_at: Mapped[datetime] = mapped_column(default=utcnow)  # 입점일
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    # 관리자 페이지 (0020)
    status: Mapped[str] = mapped_column(String(10), default="approved")
    reject_reason: Mapped[str | None] = mapped_column(String(20))  # admin.service REJECT_REASONS
    reviewed_at: Mapped[datetime | None]  # 승인·반려한 때
    plan: Mapped[str] = mapped_column(String(10), default="basic")
    requested_plan: Mapped[str | None] = mapped_column(String(10))  # 가입할 때 고른 희망 등급
    premium_start: Mapped[date | None] = mapped_column(Date)
    premium_end: Mapped[date | None] = mapped_column(Date)  # 이 날까지 (포함)
    premium_paid: Mapped[bool] = mapped_column(Boolean, default=False)  # 연회비 결제 확인 (기록만, 실제 결제 기능 X)
    # 응대·통역 언어 (0022): 쉼표로 이은 LANG_CODES. NULL = 병원이 아직 입력하지 않음 (환자 화면은 '정보 없음')
    direct_languages: Mapped[str | None] = mapped_column(String(80))  # 직원이 그 언어로 직접 응대
    interpret_languages: Mapped[str | None] = mapped_column(String(80))  # 통역(통역사·통역 서비스)으로 지원
    # 병원이 '마이 병원'에서 고친 병원 정보 (0024): 주소·연락처·진료시간·주차 묶음 (tenant/service.py HospitalInfo).
    # NULL = 고친 적 없음 → 공공데이터 값 그대로
    hospital_info: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    hospital_info_at: Mapped[datetime | None]  # 마지막으로 저장한 때

    __table_args__ = (
        Index("uq_tenants_hospital", "hospital_id", unique=True),
        CheckConstraint("status IN (" + ", ".join(f"'{x}'" for x in TENANT_STATUSES) + ")", name="status"),
        CheckConstraint("plan IN (" + ", ".join(f"'{x}'" for x in PLANS) + ")", name="plan"),
    )


class StaffUser(Base):
    __tablename__ = "staff_users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"))
    email: Mapped[str] = mapped_column(String(254))  # 소문자로 저장 (patients와 같은 규칙)
    password_hash: Mapped[str] = mapped_column(Text)  # argon2id. 로그인 API는 A (POST /auth/staff/login)
    role: Mapped[str] = mapped_column(String(10), default="staff")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    disabled_at: Mapped[datetime | None]
    last_login_at: Mapped[datetime | None]  # 관리자 페이지 '오늘 접속자' (0020)

    __table_args__ = (
        CheckConstraint("role IN (" + ", ".join(f"'{x}'" for x in STAFF_ROLES) + ")", name="role"),
        Index("uq_staff_users_email", "email", unique=True),
        Index("ix_staff_users_tenant", "tenant_id"),
    )
