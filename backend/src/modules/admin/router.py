"""관리자 API (11/30). 모두 관리자 토큰만 (core/security.py `current_admin`). 규칙은 service.py."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from core.db import get_db
from core.security import current_admin
from modules.admin import service

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(current_admin)])

Db = Annotated[Session, Depends(get_db)]


class ApproveIn(BaseModel):
    plan: Literal["basic", "premium"] | None = None  # 없으면 병원이 고른 희망 등급, 그것도 없으면 기본


class RejectIn(BaseModel):
    reason: Literal[service.REJECT_REASONS]  # type: ignore[valid-type]


class TenantUpdateIn(BaseModel):
    plan: Literal["basic", "premium"] | None = None
    premium_start: date | None = None
    premium_end: date | None = None
    premium_paid: bool | None = None
    status: Literal["approved", "suspended"] | None = None


class MemoIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class LogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    action: str
    detail: str | None
    created_at: datetime


@router.get("/summary")
def get_summary(db: Db):
    """작은 카드 3개: 새로 가입한 환자·병원, 오늘 접속자 (한국 날짜)."""
    return service.summary(db)


@router.get("/tenants")
def get_tenants(db: Db, status: str | None = Query(None, pattern=r"^[a-z,]+$"), month: str | None = Query(None)):
    """입점 병원 목록 + 그 달 정산(결제 확인 진료비·수수료·회원비·상한). status=pending이면 승인 대기만."""
    return service.list_tenants(db, status, month)


@router.post("/tenants/{tenant_id}/approve")
def approve(tenant_id: uuid.UUID, data: ApproveIn, db: Db):
    t = service.approve(db, tenant_id, data.plan)
    return {"id": t.id, "status": t.status, "plan": t.plan}


@router.post("/tenants/{tenant_id}/reject")
def reject(tenant_id: uuid.UUID, data: RejectIn, db: Db):
    t = service.reject(db, tenant_id, data.reason)
    return {"id": t.id, "status": t.status, "reject_reason": t.reject_reason}


@router.patch("/tenants/{tenant_id}")
def update(tenant_id: uuid.UUID, data: TenantUpdateIn, db: Db):
    t = service.update(db, tenant_id, data.model_dump(exclude_unset=True))
    return {"id": t.id, "status": t.status, "plan": t.plan, "premium_start": t.premium_start,
            "premium_end": t.premium_end, "premium_paid": t.premium_paid, "requests_enabled": t.requests_enabled}


@router.post("/tenants/{tenant_id}/plan-request/{decision}")
def decide_plan_request(tenant_id: uuid.UUID, decision: Literal["approve", "reject"], db: Db):
    """병원이 보낸 등급 변경 요청을 수락(등급이 바뀜)·거절(그대로) (12/2). 대기 중인 요청이 없으면 422."""
    t = service.decide_plan_request(db, tenant_id, decision == "approve")
    return {"id": t.id, "plan": t.plan, "plan_request": service.pending_plan(t), "premium_start": t.premium_start,
            "premium_end": t.premium_end, "premium_paid": t.premium_paid}


@router.get("/tenants/{tenant_id}/settlement")
def settlement(tenant_id: uuid.UUID, db: Db, month: str | None = Query(None)):
    """그 달 결제 확인 건별 내역 (예약번호 앞 8자리·결제 확인 시각·금액·수수료). 환자 정보 없음."""
    return service.settlement_detail(db, tenant_id, month)


@router.get("/tenants/{tenant_id}/logs", response_model=list[LogOut])
def get_logs(tenant_id: uuid.UUID, db: Db):
    return service.logs(db, tenant_id)


@router.post("/tenants/{tenant_id}/memo", status_code=204)
def memo(tenant_id: uuid.UUID, data: MemoIn, db: Db) -> Response:
    service.add_memo(db, tenant_id, data.text)
    return Response(status_code=204)
