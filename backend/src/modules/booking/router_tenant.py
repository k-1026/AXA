"""병원용 예약·대시보드 API (B). 모든 경로는 직원 토큰의 tenant_id로만 조회."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from core.db import get_db
from core.errors import AppError
from core.security import StaffPrincipal, current_staff
from modules.agent import assist, translate
from modules.audit import service as audit
from modules.booking import analytics, service
from modules.booking.schemas import BookingOut, ReplyDraftOut, ReplyIn, ReplyOut, StaffAction, TenantBookingOut
from modules.question import service as question_service

router = APIRouter(prefix="/tenant", tags=["tenant"])

Db = Annotated[Session, Depends(get_db)]
Staff = Annotated[StaffPrincipal, Depends(current_staff)]


def _tenant(staff: StaffPrincipal) -> uuid.UUID:
    try:
        return uuid.UUID(staff.tenant_id)
    except ValueError:
        raise AppError(401, "auth.required", "로그인이 필요합니다")


def _with_replies(db: Session, reqs: list) -> list[TenantBookingOut]:
    """요청서 + 보낸 답장 (한 번에 조회)"""
    replies = service.sent_replies(db, [r.id for r in reqs])
    asked = question_service.for_requests(db, [r.id for r in reqs])  # 방문 전 환자 질문 (A, 결정 32)
    can_translate = translate.allowed_many(db, [r.id for r in reqs])
    return [
        TenantBookingOut.model_validate(r).model_copy(update={
            "replies": [ReplyOut.model_validate(x) for x in replies[r.id]],
            "questions": [{"text_original": q.text_original, "text_translated": q.text_translated, "created_at": q.created_at}
                          for q in asked[r.id]],
            "translation_allowed": r.id in can_translate,
        })
        for r in reqs
    ]


@router.get("/booking-requests", response_model=list[TenantBookingOut])
def list_requests(
    db: Db,
    staff: Staff,
    status: str | None = None,
    start: Annotated[AwareDatetime | None, Query(alias="from")] = None,  # 시간대 필수 (11/30 코드 검증)
    end: Annotated[AwareDatetime | None, Query(alias="to")] = None,
):
    rows = _with_replies(db, service.staff_list(db, _tenant(staff), status, start, end))
    audit.log_and_commit(db, _tenant(staff), staff.staff_id, "booking.list", f"booking_requests:{len(rows)}")
    return rows


@router.get("/booking-requests/{request_id}", response_model=TenantBookingOut)
def get_request(request_id: uuid.UUID, db: Db, staff: Staff):
    out = _with_replies(db, [service.staff_get(db, _tenant(staff), request_id)])[0]
    audit.log_and_commit(db, _tenant(staff), staff.staff_id, "booking.view", f"booking_request:{request_id}")
    return out


# /{action}보다 먼저 등록해야 "replies"가 행동 이름으로 잡히지 않음
@router.post("/booking-requests/{request_id}/replies", response_model=ReplyOut, status_code=201)
def reply(request_id: uuid.UUID, body: ReplyIn, db: Db, staff: Staff):
    """상담 답장 저장·발송 (직원이 확인 창에서 보내기 = 승인). 환자는 GET /me/booking-requests의 replies로 봄"""
    out = service.staff_reply(db, _tenant(staff), staff.staff_id, request_id, body.text, ai_draft=body.ai_draft)
    audit.log_and_commit(db, _tenant(staff), staff.staff_id, "booking.reply", f"booking_request:{request_id}")
    return out


@router.post("/booking-requests/{request_id}/reply-draft", response_model=ReplyDraftOut)
def reply_draft(request_id: uuid.UUID, db: Db, staff: Staff):
    """AI 답장 초안 (12/1). 저장하지 않음 → 직원이 고쳐 POST .../replies {text, ai_draft: true}로 보냄.
    번역 동의가 없으면 422 consent.required, LLM 실패 503 agent.unavailable"""
    text = assist.reply_draft(db, _tenant(staff), request_id)
    audit.log_and_commit(db, _tenant(staff), staff.staff_id, "booking.draft", f"booking_request:{request_id}")
    return ReplyDraftOut(text=text)


@router.post("/booking-requests/{request_id}/{action}", response_model=BookingOut)
def act(
    request_id: uuid.UUID,
    action: Literal["confirm", "reject", "propose", "visited", "no-show", "paid"],
    db: Db,
    staff: Staff,
    body: StaffAction | None = None,
):
    return service.staff_act(
        db, _tenant(staff), staff.staff_id, request_id, action.replace("-", "_"),
        body.slot if body else None, reason=body.reason if body else None,
        amount=body.amount if body else None, method=body.method if body else None,
    )


@router.get("/analytics/summary")
def analytics_summary(
    db: Db,
    staff: Staff,
    start: Annotated[date | None, Query(alias="from")] = None,
    end: Annotated[date | None, Query(alias="to")] = None,
):
    """기본 기간 = 이번 달 1일 ~ 오늘 (한국 날짜)."""
    today = _today()
    start, end = analytics.period(start, end, today, limit=None)  # summary는 전처럼 기간 길이 제한 없음
    return analytics.summary(db, _tenant(staff), start, end, today)


@router.get("/analytics/series")
def analytics_series(
    db: Db,
    staff: Staff,
    start: Annotated[date | None, Query(alias="from")] = None,
    end: Annotated[date | None, Query(alias="to")] = None,
    daily: bool = False,
):
    """그래프용 구간별 숫자 (최대 12구간, 이번 기간·지난 기간). 기간 기본값은 summary와 같음, 최대 366일.
    daily=true면 하루 = 한 점 (최대 62일) — 홈 "방문자 수 일별" 카드 (11/27)"""
    start, end = analytics.period(start, end, _today(), analytics.SERIES_MAX_DAILY if daily else analytics.SERIES_MAX_DAYS)
    return analytics.series(db, _tenant(staff), start, end, daily=daily)


def _today() -> date:
    return datetime.now(ZoneInfo("Asia/Seoul")).date()


From = Annotated[date | None, Query(alias="from")]
To = Annotated[date | None, Query(alias="to")]


@router.get("/analytics/inflow")
def analytics_inflow(db: Db, staff: Staff, start: From = None, end: To = None):
    """유입·관심 탭: 언어별 상담·예약(5건 미만 숨김) · 진료항목별 상담 (11/30)."""
    return analytics.inflow(db, _tenant(staff), *analytics.period(start, end, _today()))


@router.get("/analytics/booking")
def analytics_booking(db: Db, staff: Staff, start: From = None, end: To = None):
    """상담·예약 탭: 첫 답변(진료시간 기준) · 취소·거절 사유 · 반복 변경 · 희망 요일과 확정률 (11/30)."""
    return analytics.booking(db, _tenant(staff), *analytics.period(start, end, _today()))


@router.get("/analytics/aftercare")
def analytics_aftercare(db: Db, staff: Staff, start: From = None, end: To = None):
    """사후관리 탭: 대화 태그별 수(이번·지난 기간) · 첫 답변 평균(진료시간 기준) (11/30)."""
    return analytics.aftercare(db, _tenant(staff), *analytics.period(start, end, _today()))


@router.get("/analytics/revenue")
def analytics_revenue(db: Db, staff: Staff, months: Annotated[int, Query(ge=1, le=analytics.REVENUE_MAX_MONTHS)] = 12):
    """진료·결제 확인 탭 "월별 매출 추이": 결제 확인 금액·건수를 방문 월별로, 이번 달 포함 months개 (11/30)."""
    return analytics.revenue(db, _tenant(staff), months, _today())


@router.get("/analytics/share")
def analytics_share(db: Db, staff: Staff, start: From = None, end: To = None, dept: str | None = None):
    """홈 "메디대구 전체 이용자 중 우리 병원": 비율만 (다른 병원 숫자 X). dept = 화면이 고른 진료과 (11/30)."""
    return analytics.share(db, _tenant(staff), *analytics.period(start, end, _today()), dept)


@router.post("/translations/retry")
def retry_translations(db: Db, staff: Staff) -> dict[str, int]:
    """우리 병원 글 중 번역이 빠진 것을 다시 번역 (동의가 있는 것만, 한 번에 최대 10개). 대시보드가 번역 빠진 글을 보면 부름 (11/27)."""
    return translate.retry_missing(db, _tenant(staff), limit=10)
