"""병원 계정 API (B). 대시보드 머리말·사후관리 지원 스위치·회원 등급 변경 요청(12/2)·응대·통역 언어(12/2)·병원 정보 수정(12/3)."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.db import get_db, utcnow
from core.errors import AppError
from core.security import StaffPrincipal, current_staff
from modules.admin import service as admin_service  # 등급 규칙·기록은 관리자 모듈에 (요청은 병원, 수락은 관리자)
from modules.hospital.models import Hospital
from modules.tenant.models import LANG_CODES, Tenant
from modules.tenant.service import HospitalInfo

router = APIRouter(prefix="/tenant", tags=["tenant"])

Db = Annotated[Session, Depends(get_db)]
Staff = Annotated[StaffPrincipal, Depends(current_staff)]
LangCode = Literal[LANG_CODES]  # type: ignore[valid-type]


def _split(v: str | None) -> list[str] | None:
    """저장 값(쉼표로 이은 코드) → 목록. None = 아직 입력 안 함."""
    return None if v is None else [x for x in v.split(",") if x]


def _join(codes: list[str]) -> str:
    return ",".join(c for c in LANG_CODES if c in codes)  # 중복 없이, 정해진 순서로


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
    # 응대·통역 언어 (12/2): None = 아직 입력 안 함
    direct_languages: list[str] | None = None
    interpret_languages: list[str] | None = None
    # 병원이 고친 병원 정보 (12/3): None = 고친 적 없음 (공공데이터 값 그대로)
    hospital_info: dict | None = None
    hospital_info_at: datetime | None = None

    @field_validator("direct_languages", "interpret_languages", mode="before")
    @classmethod
    def _langs(cls, v):
        return _split(v) if isinstance(v, str) else v


class TenantUpdate(BaseModel):
    aftercare_enabled: bool | None = None
    # 보낸 칸만 바꿈. 목록에 없는 코드는 422
    direct_languages: list[LangCode] | None = None
    interpret_languages: list[LangCode] | None = None
    # 병원 정보 (12/3): 묶음 전체를 보냄. null을 보내면 고친 값을 지우고 공공데이터 값으로 되돌림
    hospital_info: HospitalInfo | None = None


class LanguageSupportOut(BaseModel):
    hospital_id: int
    ykiho: str  # 환자 화면(병원 목록 JSON)의 병원 id
    direct: list[str]
    interpret: list[str]


class PublicProfileOut(BaseModel):
    hospital_id: int
    ykiho: str  # 환자 화면(병원 목록 JSON)의 병원 id
    direct: list[str] | None  # None = 언어를 아직 입력 안 함
    interpret: list[str] | None
    info: dict | None  # 병원이 고친 병원 정보 (HospitalInfo). None = 고친 적 없음
    info_at: datetime | None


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
    # 응대·통역 언어 (12/2): 환자 병원 상세·언어 필터·챗봇이 이 값을 씀. 같은 언어가 둘 다에 있으면 직접 응대로만
    if data.direct_languages is not None:
        tenant.direct_languages = _join(data.direct_languages)
    if data.interpret_languages is not None:
        tenant.interpret_languages = _join(data.interpret_languages)
    if tenant.direct_languages and tenant.interpret_languages:
        direct = tenant.direct_languages.split(",")
        tenant.interpret_languages = _join([c for c in tenant.interpret_languages.split(",") if c not in direct])
    # 병원 정보 (12/3): 환자 병원 상세·챗봇·예약 가능 시간 검사가 이 값을 씀
    if "hospital_info" in data.model_fields_set:
        tenant.hospital_info = data.hospital_info.model_dump(mode="json") if data.hospital_info else None
        tenant.hospital_info_at = utcnow() if data.hospital_info else None
    db.commit()
    db.refresh(tenant)
    return _out(db, tenant)


def language_support(db: Session) -> list[LanguageSupportOut]:
    """병원이 입력한 응대·통역 언어 (승인된 입점 병원 중 하나라도 입력한 곳). 챗봇(`chatbot/hospitals.py`)도 이 함수를 씀."""
    rows = db.execute(select(Tenant, Hospital.ykiho).join(Hospital, Hospital.id == Tenant.hospital_id).where(
        Tenant.status == "approved", Tenant.direct_languages.is_not(None) | Tenant.interpret_languages.is_not(None))
        .order_by(Tenant.hospital_id))
    return [LanguageSupportOut(hospital_id=t.hospital_id, ykiho=ykiho, direct=_split(t.direct_languages) or [],
                               interpret=_split(t.interpret_languages) or []) for t, ykiho in rows]


def public_profiles(db: Session) -> list[PublicProfileOut]:
    """병원이 입력한 언어·고친 병원 정보 (승인된 입점 병원 중 하나라도 입력한 곳)."""
    rows = db.execute(select(Tenant, Hospital.ykiho).join(Hospital, Hospital.id == Tenant.hospital_id).where(
        Tenant.status == "approved",
        Tenant.direct_languages.is_not(None) | Tenant.interpret_languages.is_not(None) | Tenant.hospital_info_at.is_not(None))
        .order_by(Tenant.hospital_id))
    return [PublicProfileOut(hospital_id=t.hospital_id, ykiho=ykiho, direct=_split(t.direct_languages),
                             interpret=_split(t.interpret_languages), info=t.hospital_info, info_at=t.hospital_info_at)
            for t, ykiho in rows]


@router.get("/public-profiles", response_model=list[PublicProfileOut])
def get_public_profiles(db: Db):
    """로그인 없이 (12/3, 예전 `/tenant/language-support`를 대신함). 환자 화면의 병원 목록·상세가 병원이 직접 넣은 값
    (진료·상담 언어 + 고친 주소·연락처·진료시간·주차)을 덮어쓰는 데 씀. 아무것도 입력하지 않은 병원은 목록에 없음."""
    return public_profiles(db)


@router.post("/me/plan-request", response_model=TenantOut)
def request_plan(data: PlanRequestIn, db: Db, staff: Staff):
    """회원 등급 변경을 요청 (12/2). 등급은 바로 바뀌지 않고, 관리자가 수락하면 바뀜 (`plan_request` = 대기 중인 희망 등급).
    지금 등급과 같으면 422. 이미 요청이 있으면 희망 등급만 바꿈."""
    return _out(db, admin_service.request_plan(db, get_tenant(db, staff), data.plan))


@router.delete("/me/plan-request", response_model=TenantOut)
def cancel_plan_request(db: Db, staff: Staff):
    """보낸 등급 변경 요청을 거둠. 요청이 없어도 200."""
    return _out(db, admin_service.cancel_plan_request(db, get_tenant(db, staff)))
