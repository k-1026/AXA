"""병원 대시보드 지표 (B). docs/dashboard-integration.md 1-1절·3-1절 `GET /tenant/analytics/summary`.

- 숫자는 `booking_requests`·`booking_events`·`replies`에서 계산. 우리 병원(tenant) 것만
- 값은 코드(`key`·`unit`)만, 화면 글자는 프론트
- 상세페이지 방문자(views) = page_events (11/27, `modules/pageview`). 날마다 다른 방문자 수의 합
- "오늘"은 한국 시간 기준
- `series`: 그래프용 구간별 숫자를 한 번에 (11/27, 대시보드가 구간마다 summary를 따로 부르던 것 → 1번). 조회 2번 후 한국 날짜로 나눔
- A 묶음 (11/30, docs/대시보드-A-집계-설계-2026-11-30.md): `inflow`(언어·진료항목) · `booking`(첫 답변·사유·반복 변경·희망 요일)
  · `revenue`(월별 매출) · `share`(플랫폼 비중, 비율만) · `aftercare`(키워드·첫 답변). 대상은 기간 안에 들어온 우리 병원 요청
"""

import uuid
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from statistics import median
from zoneinfo import ZoneInfo

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from core.errors import AppError
from modules.booking.clinic_time import clinic_minutes, is_clinic_time, week_hours
from modules.booking.models import BookingEvent, BookingRequest, Reply
from modules.pageview import service as pageview
from modules.tenant.models import Tenant

KST = ZoneInfo("Asia/Seoul")


def _utc_range(start: date, end: date) -> tuple[datetime, datetime]:
    """[start, end] (한국 날짜, 양끝 포함) → UTC [시작, 끝)"""
    a = datetime.combine(start, time.min, KST).astimezone(timezone.utc)
    b = datetime.combine(end + timedelta(days=1), time.min, KST).astimezone(timezone.utc)
    return a, b


def _count_requests(db: Session, tenant_id: uuid.UUID, a: datetime, b: datetime) -> int:
    return db.scalar(
        select(func.count()).select_from(BookingRequest).where(
            BookingRequest.tenant_id == tenant_id, BookingRequest.created_at >= a, BookingRequest.created_at < b
        )
    ) or 0


def _count_events(db: Session, tenant_id: uuid.UUID, to_status: str, a: datetime, b: datetime) -> int:
    return db.scalar(
        select(func.count())
        .select_from(BookingEvent)
        .join(BookingRequest, BookingRequest.id == BookingEvent.request_id)
        .where(
            BookingRequest.tenant_id == tenant_id,
            BookingEvent.to_status == to_status,
            BookingEvent.created_at >= a,
            BookingEvent.created_at < b,
        )
    ) or 0


def _period_numbers(db: Session, tenant_id: uuid.UUID, a: datetime, b: datetime) -> dict:
    confirmed = _count_events(db, tenant_id, "confirmed", a, b)
    cancelled = _count_events(db, tenant_id, "cancelled", a, b)
    return {
        "requests": _count_requests(db, tenant_id, a, b),
        "confirmed": confirmed,
        "visited": _count_events(db, tenant_id, "visited", a, b),
        "cancelRate": round(cancelled / confirmed * 100) if confirmed else None,
    }


def _today(db: Session, tenant_id: uuid.UUID, today: date) -> dict:
    a, b = _utc_range(today, today)
    base = select(func.count()).select_from(BookingRequest).where(BookingRequest.tenant_id == tenant_id)
    sent = exists().where(Reply.request_id == BookingRequest.id, Reply.sent_at.is_not(None))
    return {
        "newRequests": db.scalar(base.where(BookingRequest.status == "pending")) or 0,
        "waitingPatient": db.scalar(base.where(BookingRequest.status == "proposed")) or 0,
        "visitsToday": db.scalar(
            base.where(
                BookingRequest.status == "confirmed",
                BookingRequest.confirmed_slot >= a,
                BookingRequest.confirmed_slot < b,
            )
        )
        or 0,
        "unanswered": db.scalar(base.where(BookingRequest.status == "pending", ~sent)) or 0,
    }


def summary(db: Session, tenant_id: uuid.UUID, start: date, end: date, today: date | None = None) -> dict:
    days = (end - start).days + 1
    prev_end = start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=days - 1)
    now = _period_numbers(db, tenant_id, *_utc_range(start, end))
    prev = _period_numbers(db, tenant_id, *_utc_range(prev_start, prev_end))
    hospital_id = db.scalar(select(Tenant.hospital_id).where(Tenant.id == tenant_id))
    views = (pageview.count_views(db, hospital_id, start, end), pageview.count_views(db, hospital_id, prev_start, prev_end))

    suppressed = []
    if now["cancelRate"] is None:
        suppressed.append("cancelRate")
    kpi = [
        {"key": "views", "now": views[0], "prev": views[1], "unit": "count"},
        {"key": "requests", "now": now["requests"], "prev": prev["requests"], "unit": "count"},
        {"key": "confirmed", "now": now["confirmed"], "prev": prev["confirmed"], "unit": "count"},
        {"key": "visited", "now": now["visited"], "prev": prev["visited"], "unit": "count"},
        {"key": "cancelRate", "now": now["cancelRate"], "prev": prev["cancelRate"], "unit": "percent", "lowerIsBetter": True},
    ]
    return {
        "period": {
            "from": start.isoformat(),
            "to": end.isoformat(),
            "prevFrom": prev_start.isoformat(),
            "prevTo": prev_end.isoformat(),
        },
        "kpi": kpi,
        "funnel": [
            {"key": "requests", "n": now["requests"]},
            {"key": "confirmed", "n": now["confirmed"]},
            {"key": "visited", "n": now["visited"]},
        ],
        "today": _today(db, tenant_id, today or datetime.now(KST).date()),
        "suppressed": suppressed,
    }


SERIES_MAX_BUCKETS = 12  # 그래프 점 수 (프론트 KpiTrends와 같게)
SERIES_MAX_DAYS = 366
SERIES_MAX_DAILY = 62


def _kst_day(ts: datetime) -> date:
    if ts.tzinfo is None:  # SQLite(테스트)는 시간대 없이 돌려줌 → UTC로 저장된 값
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(KST).date()


def series(db: Session, tenant_id: uuid.UUID, start: date, end: date, daily: bool = False) -> dict:
    """[start, end]를 최대 12구간으로 나눠 구간마다 요청·확정·방문·취소율. 지난 기간(같은 길이 바로 앞)도 같은 위치로 나눔.

    구간 숫자는 그 구간으로 summary를 부른 kpi의 now와 같음."""
    days = (end - start).days + 1
    size = 1 if daily else -(-days // SERIES_MAX_BUCKETS)  # daily: 하루 = 한 점 (홈 "방문자 수 일별" 카드, 최대 SERIES_MAX_DAILY일)
    prev_start = start - timedelta(days=days)
    a, _ = _utc_range(prev_start, prev_start)
    _, b = _utc_range(end, end)

    per_day: Counter[tuple[str, date]] = Counter()
    created = db.scalars(
        select(BookingRequest.created_at).where(
            BookingRequest.tenant_id == tenant_id, BookingRequest.created_at >= a, BookingRequest.created_at < b
        )
    )
    for ts in created:
        per_day["requests", _kst_day(ts)] += 1
    events = db.execute(
        select(BookingEvent.to_status, BookingEvent.created_at)
        .join(BookingRequest, BookingRequest.id == BookingEvent.request_id)
        .where(
            BookingRequest.tenant_id == tenant_id,
            BookingEvent.to_status.in_(("confirmed", "cancelled", "visited")),
            BookingEvent.created_at >= a,
            BookingEvent.created_at < b,
        )
    )
    for to_status, ts in events:
        per_day[to_status, _kst_day(ts)] += 1
    hospital_id = db.scalar(select(Tenant.hospital_id).where(Tenant.id == tenant_id))
    for d, n in pageview.views_per_day(db, hospital_id, prev_start, end).items():
        per_day["views", d] += n

    def numbers(d0: date, d1: date) -> dict:
        span = [d0 + timedelta(days=i) for i in range((d1 - d0).days + 1)]
        n = {k: sum(per_day[k, d] for d in span) for k in ("views", "requests", "confirmed", "visited", "cancelled")}
        return {
            "views": n["views"],
            "requests": n["requests"],
            "confirmed": n["confirmed"],
            "visited": n["visited"],
            "cancelRate": round(n["cancelled"] / n["confirmed"] * 100) if n["confirmed"] else None,
        }

    buckets = []
    for i in range(0, days, size):
        j = min(i + size, days) - 1
        buckets.append({
            "from": (start + timedelta(days=i)).isoformat(),
            "to": (start + timedelta(days=j)).isoformat(),
            "now": numbers(start + timedelta(days=i), start + timedelta(days=j)),
            "prev": numbers(prev_start + timedelta(days=i), prev_start + timedelta(days=j)),
        })
    return {"size": size, "buckets": buckets}


# ---------- A 묶음 (11/30) ----------

PERIOD_MAX_DAYS = 366
SMALL_N = 5  # 언어 칸: 상담 5건 미만이면 숨김 (dashboard-integration.md 5-2)
SMALL_AVG = 3  # 첫 답변 중앙값·평균: 응답 3건 미만이면 숨김 (11/30)
DAY_CODES = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def period(start: date | None, end: date | None, today: date, limit: int | None = PERIOD_MAX_DAYS) -> tuple[date, date]:
    """기본 이번 달 1일~오늘 (한국 날짜). from > to 이거나 limit일 넘으면 422 (limit None = 제한 없음)."""
    end = end or today
    start = start or end.replace(day=1)
    if start > end or (limit is not None and (end - start).days + 1 > limit):
        raise AppError(422, "validation", "기간이 올바르지 않습니다", {"errors": [{"loc": ["from"], "type": "range"}]})
    return start, end


def _prev(start: date, end: date) -> tuple[date, date]:
    days = (end - start).days + 1
    prev_end = start - timedelta(days=1)
    return prev_end - timedelta(days=days - 1), prev_end


def _period_out(start: date, end: date) -> dict:
    ps, pe = _prev(start, end)
    return {"from": start.isoformat(), "to": end.isoformat(), "prevFrom": ps.isoformat(), "prevTo": pe.isoformat()}


def _requests_in(db: Session, tenant_id: uuid.UUID, start: date, end: date) -> list[BookingRequest]:
    a, b = _utc_range(start, end)
    return list(db.scalars(select(BookingRequest).where(
        BookingRequest.tenant_id == tenant_id, BookingRequest.created_at >= a, BookingRequest.created_at < b)))


def _events(db: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, list[BookingEvent]]:
    out: dict[uuid.UUID, list[BookingEvent]] = defaultdict(list)
    if ids:
        for e in db.scalars(select(BookingEvent).where(BookingEvent.request_id.in_(ids)).order_by(BookingEvent.created_at)):
            out[e.request_id].append(e)
    return out


def _confirmed(events: dict[uuid.UUID, list[BookingEvent]]) -> set[uuid.UUID]:
    return {rid for rid, evs in events.items() if any(e.to_status == "confirmed" for e in evs)}


def _ranked(c: Counter, key: str) -> list[dict]:
    return [{key: k, "n": n} for k, n in sorted(c.items(), key=lambda x: (-x[1], x[0]))]


def inflow(db: Session, tenant_id: uuid.UUID, start: date, end: date) -> dict:
    reqs = _requests_in(db, tenant_id, start, end)
    ok = _confirmed(_events(db, [r.id for r in reqs]))
    consults, bookings = Counter(r.lang for r in reqs), Counter(r.lang for r in reqs if r.id in ok)
    languages, suppressed = [], []
    for lang, n in sorted(consults.items(), key=lambda x: (-x[1], x[0])):
        if n < SMALL_N:
            languages.append({"lang": lang, "consults": None, "bookings": None})
            suppressed.append(f"languages.{lang}")
        else:
            languages.append({"lang": lang, "consults": n, "bookings": bookings[lang]})
    treat = Counter(r.treatment for r in reqs if r.treatment)
    treatments = [{"treatment": k, "consults": n, "views": None} for k, n in sorted(treat.items(), key=lambda x: (-x[1], x[0]))]
    return {"period": _period_out(start, end), "languages": languages, "treatments": treatments, "suppressed": suppressed}


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def _first_reply_minutes(db: Session, reqs: list[BookingRequest], events: dict, week) -> list[int]:
    """요청마다 병원의 첫 응답(보낸 답장·병원 직원의 상태 변경 중 빠른 것)까지 진료시간 기준 분. 응답 없는 요청은 뺌."""
    ids = [r.id for r in reqs]
    first_reply: dict[uuid.UUID, datetime] = {}
    if ids:
        rows = db.execute(select(Reply.request_id, func.min(Reply.sent_at)).where(
            Reply.request_id.in_(ids), Reply.sent_at.is_not(None)).group_by(Reply.request_id))
        first_reply = {rid: _aware(sent) for rid, sent in rows}
    out = []
    for r in reqs:
        times = [_aware(e.created_at) for e in events.get(r.id, []) if e.actor_type == "staff"]
        if r.id in first_reply:
            times.append(first_reply[r.id])
        if times:
            out.append(clinic_minutes(_aware(r.created_at), min(times), week))
    return out


def _median_min(mins: list[int]) -> int | None:
    return round(median(mins)) if len(mins) >= SMALL_AVG else None


def _first_slot_day(r: BookingRequest) -> str | None:
    """첫 희망 일시의 한국 요일 코드. 비었거나 형식이 깨졌으면 None."""
    slots = r.preferred_slots or []
    if not slots:
        return None
    try:
        d = datetime.fromisoformat(str(slots[0]).replace("Z", "+00:00"))
    except ValueError:
        return None
    return DAY_CODES[d.astimezone(KST).weekday()] if d.tzinfo else None


def booking(db: Session, tenant_id: uuid.UUID, start: date, end: date) -> dict:
    hospital_id = db.scalar(select(Tenant.hospital_id).where(Tenant.id == tenant_id))
    week = week_hours(db, hospital_id)
    reqs = _requests_in(db, tenant_id, start, end)
    events = _events(db, [r.id for r in reqs])
    mins = _first_reply_minutes(db, reqs, events, week)
    prev_reqs = _requests_in(db, tenant_id, *_prev(start, end))
    prev_mins = _first_reply_minutes(db, prev_reqs, _events(db, [r.id for r in prev_reqs]), week)
    enough = len(mins) >= SMALL_AVG
    first_reply = {
        "medianMin": _median_min(mins),
        "prevMedianMin": _median_min(prev_mins),
        "within1h": round(sum(m <= 60 for m in mins) / len(mins) * 100) if enough else None,
        "outsideHours": round(sum(not is_clinic_time(_aware(r.created_at), week) for r in reqs) / len(reqs) * 100)
        if len(reqs) >= SMALL_AVG else None,
        "n": len(mins),
    }
    cancel, reject = Counter(), Counter()
    repeat = 0
    for evs in events.values():
        for e in evs:
            if e.to_status == "cancelled":
                cancel[e.reason or "none"] += 1
            elif e.to_status == "rejected":
                reject[e.reason or "none"] += 1
        repeat += sum(e.to_status == "proposed" for e in evs) >= 2
    ok = _confirmed(events)
    req_day, ok_day = Counter(), Counter()
    for r in reqs:
        d = _first_slot_day(r)
        if d:
            req_day[d] += 1
            ok_day[d] += r.id in ok
    return {
        "period": _period_out(start, end),
        "firstReply": first_reply,
        "cancelReasons": _ranked(cancel, "reason"),
        "rejectReasons": _ranked(reject, "reason"),
        "repeatChanges": repeat,
        "preferredDays": [{"day": d, "req": req_day[d], "ok": ok_day[d]} for d in DAY_CODES],
        "suppressed": [] if enough else ["firstReply"],
    }
