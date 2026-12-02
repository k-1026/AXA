"""병원 계정 API (B). 대시보드 머리말·사후관리 지원 스위치·회원 등급 변경 요청(12/2)."""

import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from core.db import get_db
from core.errors import AppError
from core.security import StaffPrincipal, current_staff
from modules.admin import service as admin_service  # 등급 규칙·기록은 관리자 모듈에 (요청은 병원, 수락은 관리자)
from modules.tenant.models import Tenant

router = APIRouter(prefix="/tenant", tags=["tenant"])

Db = Annotated[Session, Depends(get_db)]
Staff = Annotated[StaffPrincipal, Depends(current_staff)]


class TenantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    hospital_id: int
    display_name: str
    registration_no: str | None
    requests_enabled: bool
    aftercare_enabled: bool
    # 관리자 페이지 (11/30): 승인 대기면 대시보드에 안내, 등급은 '마이 병원'에 표시
    status: str
    reject_reason: str | None
    plan: str
    premium_end: date | None
    # 등급 변경 요청 (12/2): 대기 중인 희망 등급 · 가장 최근 요청의 결과(approved·rejected, 대기 중이면 None)
    plan_request: str | None = None
    plan_request_result: str | None = None


class TenantUpdate(BaseModel):
    aftercare_enabled: bool | None = None


class PlanRequestIn(BaseModel):
    plan: Literal["basic", "premium"]


def _out(db: Session, tenant: Tenant) -> TenantOut:
    out = TenantOut.model_validate(tenant)
    out.plan_request = admin_service.pending_plan(tenant)
    out.plan_request_result = None if out.plan_request else admin_service.last_plan_decision(db, tenant.id)
    return out


def get_tenant(db: Session, staff: StaffPrincipal) -> Tenant:
    try:
        tenant = db.get(Tenant, uuid.UUID(staff.tenant_id))
    except ValueError:
        tenant = None
    if tenant is None:
        raise AppError(401, "auth.required", "로그인이 필요합니다")
    return tenant


@router.get("/me", response_model=TenantOut)
def get_me(db: Db, staff: Staff):
    return _out(db, get_tenant(db, staff))


@router.patch("/me", response_model=TenantOut)
def update_me(data: TenantUpdate, db: Db, staff: Staff):
    """사후관리 지원 켜기·끄기. 끄면 환자 사이트 '사후관리 지원' 필터에서 빠지고 새 사후관리 문의를 받지 않음
    (이미 있는 대화는 병원이 계속 볼 수 있음)."""
    tenant = get_tenant(db, staff)
    if data.aftercare_enabled is not None:
        tenant.aftercare_enabled = data.aftercare_enabled
    db.commit()
    db.refresh(tenant)
    return _out(db, tenant)


@router.post("/me/plan-request", response_model=TenantOut)
def request_plan(data: PlanRequestIn, db: Db, staff: Staff):
    """회원 등급 변경을 요청 (12/2). 등급은 바로 바뀌지 않고, 관리자가 수락하면 바뀜 (`plan_request` = 대기 중인 희망 등급).
    지금 등급과 같으면 422. 이미 요청이 있으면 희망 등급만 바꿈."""
    return _out(db, admin_service.request_plan(db, get_tenant(db, staff), data.plan))


@router.delete("/me/plan-request", response_model=TenantOut)
def cancel_plan_request(db: Db, staff: Staff):
    """보낸 등급 변경 요청을 거둠. 요청이 없어도 200."""
    return _out(db, admin_service.cancel_plan_request(db, get_tenant(db, staff)))
