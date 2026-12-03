"""관리자 페이지 규칙 (11/30). 화면: apps/web-platform `/admin`, 구성안: docs/admin/관리자페이지-구성안.md

- 요약: 새로 가입한 환자·병원(오늘·어제·7일·누적), 오늘 접속자(사이트 방문 · 환자 로그인 · 직원 로그인). 날짜는 한국 기준
- 입점 신청: pending → 승인(approved, 상담 요청 받음) / 반려(rejected, 사유 코드)
- 입점 병원 관리: 등급(basic/premium) · 프리미엄 기간 · 연회비 결제 확인 · 일시정지(suspended, 상담 요청 막음)
- 수수료: 병원이 '결제 확인'(booking paid, 결정 38)한 진료비 × 등급 요율. **계산·표시만** — 결제·청구 기능 X (AGENTS.md 6절)
- 상한: (수수료 + 그 달 회원비) ÷ 결제 확인 진료비 ≤ 종별 상한 (의원 30% · 병원 20% · 상급종합 15%, 통합 고시)
- 바꾼 것은 admin_logs에 한 줄씩
- 등급 변경 요청 (12/2): 병원이 대시보드에서 요청(`requested_plan`) → 관리자가 수락하면 등급이 바뀌고, 거절하면 그대로.
  새 칸 없이 `requested_plan`을 씀 — 입점한 병원의 `requested_plan`이 지금 등급과 다르면 '요청 대기'
"""

import uuid
from calendar import monthrange
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.db import utcnow
from core.errors import AppError
from modules.admin.models import AdminLog
from modules.auth.models import AuthSession
from modules.booking.models import BookingEvent, BookingRequest
from modules.hospital.models import Hospital
from modules.pageview.models import SiteVisit
from modules.patient.models import Patient
from modules.tenant.models import StaffUser, Tenant

KST = ZoneInfo("Asia/Seoul")
FEE_RATE = {"basic": 0.13, "premium": 0.08}  # 요금안 v4 (가정값, docs/subscription-plans.md)
PREMIUM_MONTHLY = 150_000  # 연 180만 원 ÷ 12
PLAN_KO = {"basic": "기본", "premium": "프리미엄"}
REJECT_REASONS = ("no_registration", "not_in_registry", "info_mismatch", "other")
EXPIRING_DAYS = 14  # 프리미엄 만료 이만큼 남으면 '확인할 것'


def today_kst() -> date:
    return datetime.now(KST).date()


def _start_utc(d: date) -> datetime:
    return datetime.combine(d, time(0), KST).astimezone(timezone.utc)


def cap_rate(type_name_ko: str | None) -> float:
    """종별 수수료 상한 (외국인환자 유치 수수료율 통합 고시): 상급종합 15% · 병원급 20% · 의원급 30%."""
    name = type_name_ko or ""
    if "상급종합" in name:
        return 0.15
    if name.endswith("병원"):  # 병원·종합병원·치과병원·한방병원·요양병원
        return 0.20
    return 0.30  # 의원·치과의원·한의원, 종별 모름은 의원으로


# ── 요약 카드 ──
def summary(db: Session, today: date | None = None) -> dict:
    today = today or today_kst()
    t0, y0, w0 = _start_utc(today), _start_utc(today - timedelta(days=1)), _start_utc(today - timedelta(days=6))

    def count(model, col, start=None, end=None, *extra):
        q = select(func.count()).select_from(model)
        if start is not None:
            q = q.where(col >= start)
        if end is not None:
            q = q.where(col < end)
        for e in extra:
            q = q.where(e)
        return db.scalar(q) or 0

    patients = dict(today=count(Patient, Patient.created_at, t0), yesterday=count(Patient, Patient.created_at, y0, t0),
                    week=count(Patient, Patient.created_at, w0), total=count(Patient, Patient.created_at))
    hospitals = dict(today=count(Tenant, Tenant.created_at, t0), yesterday=count(Tenant, Tenant.created_at, y0, t0),
                     week=count(Tenant, Tenant.created_at, w0),
                     pending=count(Tenant, Tenant.created_at, None, None, Tenant.status == "pending"),
                     approved=count(Tenant, Tenant.created_at, None, None, Tenant.status.in_(("approved", "suspended"))))
    visits_today = db.scalar(select(func.count()).select_from(SiteVisit).where(SiteVisit.day == today)) or 0
    visits_yesterday = db.scalar(
        select(func.count()).select_from(SiteVisit).where(SiteVisit.day == today - timedelta(days=1))) or 0
    patient_logins = db.scalar(
        select(func.count(func.distinct(AuthSession.patient_id))).where(AuthSession.created_at >= t0)) or 0
    staff_logins = count(StaffUser, StaffUser.last_login_at, t0)
    visitors = dict(today=visits_today, yesterday=visits_yesterday, patient_logins=patient_logins, staff_logins=staff_logins)
    return dict(day=today.isoformat(), patients=patients, hospitals=hospitals, visitors=visitors)


# ── 입점 병원 목록 + 이번 달 정산 ──
def month_range(month: str | None) -> tuple[date, date]:
    """'2026-11' → (11/1, 11/30). 없으면 이번 달 (한국 날짜)."""
    if month:
        try:
            y, m = (int(x) for x in month.split("-"))
            first = date(y, m, 1)
            if not 2000 <= y <= 2100:  # 9999-12 등은 시간대 계산에서 500이었음 (11/30 코드 검증)
                raise ValueError(month)
        except ValueError:
            raise AppError(422, "validation", "월은 YYYY-MM 형식입니다", {"field": "month"})
    else:
        first = today_kst().replace(day=1)
    return first, first.replace(day=monthrange(first.year, first.month)[1])


def _premium_active(t: Tenant, first: date, last: date) -> bool:
    return t.plan == "premium" and (t.premium_start is None or t.premium_start <= last) and (
        t.premium_end is None or t.premium_end >= first)


def _paid_rows(db: Session, tenant_ids: list[uuid.UUID], first: date, last: date):
    """그 달(한국 날짜)에 '결제 확인'으로 바뀐 예약. → (tenant_id, request_id, 결제 확인 시각, 금액)"""
    if not tenant_ids:
        return []
    paid_at = (
        select(BookingEvent.request_id, func.max(BookingEvent.created_at).label("at"))
        .where(BookingEvent.to_status == "paid").group_by(BookingEvent.request_id).subquery()
    )
    return db.execute(
        select(BookingRequest.tenant_id, BookingRequest.id, paid_at.c.at, BookingRequest.paid_amount)
        .join(paid_at, paid_at.c.request_id == BookingRequest.id)
        .where(BookingRequest.tenant_id.in_(tenant_ids), BookingRequest.status == "paid",
               paid_at.c.at >= _start_utc(first), paid_at.c.at < _start_utc(last + timedelta(days=1)))
        .order_by(paid_at.c.at)
    ).all()


def _settle(t: Tenant, hospital_type: str | None, amounts: list[int], first: date, last: date) -> dict:
    paid_total = sum(amounts)
    rate = FEE_RATE[t.plan]
    fee = round(paid_total * rate)
    member = PREMIUM_MONTHLY if _premium_active(t, first, last) else 0
    cap = cap_rate(hospital_type)
    ratio = (fee + member) / paid_total if paid_total else None
    over = ratio is not None and ratio > cap
    # 상한을 넘으면 넘는 만큼 회원비에서 뺌 (compliance 2-3 안전장치). 0건인 달 회원비는 복지부 회신 전까지 받지 않음
    member_due = member
    if paid_total == 0:
        member_due = 0
    elif over:
        member_due = max(0, round(paid_total * cap) - fee)
    return dict(paid_count=len(amounts), paid_total=paid_total, rate=rate, fee=fee, member_fee=member,
                member_due=member_due, total_due=fee + member_due, cap=cap, ratio=ratio, over_cap=over)


def _flags(t: Tenant, s: dict | None, today: date) -> list[str]:
    out = []
    if s and s["over_cap"]:
        out.append("over_cap")
    elif s and s["ratio"] is not None and s["ratio"] > s["cap"] * 0.9:
        out.append("near_cap")
    if t.plan == "premium" and t.premium_end and 0 <= (t.premium_end - today).days <= EXPIRING_DAYS:
        out.append("expiring")
    if t.plan == "premium" and t.premium_end and t.premium_end < today:
        out.append("expired")
    if t.plan == "premium" and not t.premium_paid:
        out.append("unpaid")
    if pending_plan(t):
        out.append("plan_request")
    return out


def list_tenants(db: Session, status: str | None = None, month: str | None = None) -> dict:
    first, last = month_range(month)
    q = select(Tenant, Hospital).outerjoin(Hospital, Hospital.id == Tenant.hospital_id).order_by(Tenant.created_at.desc())
    if status:
        q = q.where(Tenant.status.in_(status.split(",")))
    rows = db.execute(q).all()
    owners = dict(db.execute(
        select(StaffUser.tenant_id, StaffUser.email).where(StaffUser.role == "owner",
                                                           StaffUser.tenant_id.in_([t.id for t, _ in rows]))
    ).all()) if rows else {}
    amounts: dict[uuid.UUID, list[int]] = {}
    for tid, _rid, _at, amt in _paid_rows(db, [t.id for t, _ in rows], first, last):
        amounts.setdefault(tid, []).append(amt or 0)
    today = today_kst()
    items = []
    for t, h in rows:
        htype = h.type_name_ko if h else None
        s = _settle(t, htype, amounts.get(t.id, []), first, last) if t.status in ("approved", "suspended") else None
        items.append(dict(
            id=t.id, hospital_id=t.hospital_id, name=t.display_name, district=h.sggu if h else None, type_name=htype,
            registration_no=t.registration_no, in_registry=bool(h and h.is_registered_facility), is_demo=bool(h and h.is_demo),
            owner_email=_mask(owners.get(t.id)), status=t.status, reject_reason=t.reject_reason,
            requests_enabled=t.requests_enabled, plan=t.plan, requested_plan=t.requested_plan, plan_request=pending_plan(t),
            premium_start=t.premium_start, premium_end=t.premium_end, premium_paid=t.premium_paid,
            created_at=t.created_at, reviewed_at=t.reviewed_at, settlement=s, flags=_flags(t, s, today),
        ))
    return dict(month=first.strftime("%Y-%m"), items=items)


def _mask(email: str | None) -> str | None:
    """관리자 화면에도 이메일은 앞 2글자만 (ow***@example.com)."""
    if not email or "@" not in email:
        return email
    name, domain = email.split("@", 1)
    return f"{name[:2]}***@{domain}"


def settlement_detail(db: Session, tenant_id: uuid.UUID, month: str | None) -> dict:
    t = _get(db, tenant_id)
    h = db.get(Hospital, t.hospital_id)
    first, last = month_range(month)
    rows = _paid_rows(db, [t.id], first, last)
    rate = FEE_RATE[t.plan]
    items = [dict(request_no=str(rid)[:8], paid_at=at, amount=amt or 0, fee=round((amt or 0) * rate)) for _, rid, at, amt in rows]
    return dict(month=first.strftime("%Y-%m"), items=items,
                **_settle(t, h.type_name_ko if h else None, [i["amount"] for i in items], first, last))


# ── 승인·반려·변경 ──
def _get(db: Session, tenant_id: uuid.UUID) -> Tenant:
    t = db.get(Tenant, tenant_id)
    if t is None:
        raise AppError(404, "not_found", "병원 계정을 찾을 수 없습니다")
    return t


def _log(db: Session, tenant_id: uuid.UUID, action: str, detail: str | None) -> None:
    db.add(AdminLog(tenant_id=tenant_id, action=action, detail=detail))


def _bad(message: str, **detail) -> AppError:
    return AppError(422, "validation", message, detail)


def _premium_year(start: date) -> date:
    try:
        return start.replace(year=start.year + 1) - timedelta(days=1)
    except ValueError:  # 2/29
        return start.replace(year=start.year + 1, day=28)


def approve(db: Session, tenant_id: uuid.UUID, plan: str | None = None) -> Tenant:
    t = _get(db, tenant_id)
    if t.status != "pending":
        raise _bad("승인 대기 중인 병원만 승인할 수 있습니다", status=t.status)
    h = db.get(Hospital, t.hospital_id)
    t.status, t.reviewed_at, t.reject_reason = "approved", utcnow(), None
    t.requests_enabled = bool(h and h.is_registered_facility)  # 등록 유치의료기관만 상담 요청
    t.plan = plan or t.requested_plan or "basic"
    t.requested_plan = None  # 희망 등급은 여기서 끝 — 그 뒤 값은 '등급 변경 요청'으로 씀 (12/2)
    if t.plan == "premium":
        t.premium_start = today_kst()
        t.premium_end = _premium_year(t.premium_start)
        t.premium_paid = False
    _log(db, t.id, "approve", f"등급 {PLAN_KO[t.plan]}")
    db.commit()
    return t


def reject(db: Session, tenant_id: uuid.UUID, reason: str) -> Tenant:
    t = _get(db, tenant_id)
    if t.status != "pending":
        raise _bad("승인 대기 중인 병원만 반려할 수 있습니다", status=t.status)
    t.status, t.reviewed_at, t.reject_reason, t.requests_enabled = "rejected", utcnow(), reason, False
    _log(db, t.id, "reject", reason)
    db.commit()
    return t


def update(db: Session, tenant_id: uuid.UUID, changes: dict) -> Tenant:
    """등급·프리미엄 기간·연회비 확인·상태(운영/일시정지). 승인된(또는 정지된) 병원만."""
    t = _get(db, tenant_id)
    if t.status not in ("approved", "suspended"):
        raise _bad("입점 승인된 병원만 바꿀 수 있습니다", status=t.status)
    done = []
    if changes.get("plan") and changes["plan"] != t.plan:
        t.plan = changes["plan"]
        t.requested_plan = None  # 관리자가 직접 바꾸면 대기 중인 변경 요청은 끝난 것으로
        done.append(f"등급 {PLAN_KO[t.plan]}")
        if t.plan == "premium" and "premium_start" not in changes:
            t.premium_start = today_kst()
            t.premium_end = _premium_year(t.premium_start)
            t.premium_paid = False
    for key in ("premium_start", "premium_end"):
        if key in changes and changes[key] != getattr(t, key):
            setattr(t, key, changes[key])
            done.append(f"{'프리미엄 시작일' if key == 'premium_start' else '프리미엄 만료일'} {changes[key]}")
    if t.premium_start and t.premium_end and t.premium_end < t.premium_start:
        db.rollback()
        raise _bad("프리미엄 만료일이 시작일보다 빠릅니다", field="premium_end")
    if "premium_paid" in changes and changes["premium_paid"] != t.premium_paid:
        t.premium_paid = changes["premium_paid"]
        done.append("연회비 결제 확인" if t.premium_paid else "연회비 미확인")
    if changes.get("status") and changes["status"] != t.status:
        t.status = changes["status"]
        h = db.get(Hospital, t.hospital_id)
        t.requests_enabled = t.status == "approved" and bool(h and h.is_registered_facility)
        done.append("일시정지" if t.status == "suspended" else "운영 재개")
    if done:
        _log(db, t.id, "update", " · ".join(done))
    db.commit()
    return t


# ── 등급 변경 요청 (12/2): 병원이 요청 → 관리자가 수락·거절 ──
PLAN_REQ = "등급 변경 요청"  # admin_logs detail 머리말 (기록 종류 칸은 update 그대로 — 새 칸·새 종류 없이)


def pending_plan(t: Tenant) -> str | None:
    """대기 중인 변경 요청의 희망 등급. 입점(또는 정지)한 병원이고 지금 등급과 다를 때만."""
    if t.status in ("approved", "suspended") and t.requested_plan and t.requested_plan != t.plan:
        return t.requested_plan
    return None


def request_plan(db: Session, t: Tenant, plan: str) -> Tenant:
    """병원이 등급 변경을 요청. 등급은 바뀌지 않음 — 관리자가 수락해야 바뀜. 다시 요청하면 희망 등급만 바뀜."""
    if t.status != "approved":
        raise _bad("입점 승인된 병원만 등급 변경을 요청할 수 있습니다", status=t.status)
    if plan == t.plan:
        raise _bad("지금 등급과 같습니다", plan=plan)
    if t.requested_plan != plan:
        t.requested_plan = plan
        _log(db, t.id, "update", f"{PLAN_REQ}: {PLAN_KO[t.plan]} → {PLAN_KO[plan]} (병원)")
    db.commit()
    return t


def cancel_plan_request(db: Session, t: Tenant) -> Tenant:
    if pending_plan(t):
        t.requested_plan = None
        _log(db, t.id, "update", f"{PLAN_REQ} 취소 (병원)")
    db.commit()
    return t


def decide_plan_request(db: Session, tenant_id: uuid.UUID, accept: bool) -> Tenant:
    """관리자가 수락하면 등급 변경(프리미엄이면 오늘부터 1년·연회비 미확인), 거절하면 요청만 지움."""
    t = _get(db, tenant_id)
    want = pending_plan(t)
    if want is None:
        raise _bad("대기 중인 등급 변경 요청이 없습니다", plan=t.plan)
    before = t.plan
    t.requested_plan = None
    if accept:
        t.plan = want
        if want == "premium":
            t.premium_start = today_kst()
            t.premium_end = _premium_year(t.premium_start)
            t.premium_paid = False
    _log(db, t.id, "update", f"{PLAN_REQ} {'수락' if accept else '거절'}: {PLAN_KO[before]} → {PLAN_KO[want]}")
    db.commit()
    return t


def last_plan_decision(db: Session, tenant_id: uuid.UUID) -> str | None:
    """병원 화면용: 가장 최근 변경 요청이 어떻게 끝났는지 — approved · rejected. 대기 중·취소·요청한 적 없으면 None."""
    detail = db.scalar(
        select(AdminLog.detail).where(AdminLog.tenant_id == tenant_id, AdminLog.action == "update",
                                      AdminLog.detail.like(f"{PLAN_REQ}%"))
        .order_by(AdminLog.created_at.desc(), AdminLog.id.desc()).limit(1)
    )
    if not detail:
        return None
    return "approved" if detail.startswith(f"{PLAN_REQ} 수락") else "rejected" if detail.startswith(f"{PLAN_REQ} 거절") else None


def add_memo(db: Session, tenant_id: uuid.UUID, text: str) -> None:
    _get(db, tenant_id)
    _log(db, tenant_id, "memo", text)
    db.commit()


def logs(db: Session, tenant_id: uuid.UUID, limit: int = 30) -> list[AdminLog]:
    _get(db, tenant_id)
    return list(db.scalars(
        select(AdminLog).where(AdminLog.tenant_id == tenant_id).order_by(AdminLog.created_at.desc(), AdminLog.id.desc()).limit(limit)
    ))
