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
from modules.question.models import BookingQuestion
from modules.question.topics import TOPICS, classify
from modules.satisfaction.models import SAT_TAGS, Satisfaction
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


DATE_MIN, DATE_MAX = date(2000, 1, 1), date(2100, 12, 31)  # 받을 수 있는 날짜 (밖이면 시간대 계산에서 OverflowError → 500이었음, 11/30)


def check_date_bounds(*days: date | None) -> None:
    """2000-01-01~2100-12-31 밖이면 422 validation."""
    if any(d is not None and not DATE_MIN <= d <= DATE_MAX for d in days):
        raise AppError(422, "validation", "날짜가 올바르지 않습니다", {"errors": [{"loc": ["from"], "type": "range"}]})


def period(start: date | None, end: date | None, today: date, limit: int | None = PERIOD_MAX_DAYS) -> tuple[date, date]:
    """기본 이번 달 1일~오늘 (한국 날짜). from > to 이거나 limit일 넘으면 422 (limit None = 제한 없음)."""
    end = end or today
    start = start or end.replace(day=1)
    check_date_bounds(start, end)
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
    # 상세 버튼·관심 진료항목 (11/30 B·C 묶음): 기간 안 방문 30회 미만이면 숨김 (조회·클릭 소표본, dashboard-integration 5-2)
    hospital_id = db.scalar(select(Tenant.hospital_id).where(Tenant.id == tenant_id))
    hidden = pageview.count_views(db, hospital_id, start, end) < SHARE_MIN_VIEWS
    treat = Counter(r.treatment for r in reqs if r.treatment)
    seen = Counter() if hidden else Counter(pageview.target_counts(db, hospital_id, "interest", start, end))
    treatments = [{"treatment": k, "consults": treat[k], "views": None if hidden else seen[k]}
                  for k in sorted(set(treat) | set(seen), key=lambda k: (-treat[k], -seen[k], k))]
    buttons = None
    if hidden:
        suppressed += ["buttons", "treatments.views"]
    else:
        clicks = pageview.target_counts(db, hospital_id, "click", start, end)
        buttons = [{"target": k, "n": n} for k, n in sorted(clicks.items(), key=lambda x: (-x[1], x[0]))]
    return {"period": _period_out(start, end), "languages": languages, "treatments": treatments, "buttons": buttons,
            "preVisitTopics": _pre_visit_topics(db, tenant_id, start, end), "suppressed": suppressed}


def _pre_visit_topics(db: Session, tenant_id: uuid.UUID, start: date, end: date) -> list[dict]:
    """기간 안 우리 병원에 온 방문 전 질문을 주제별로 셈 (question/topics.py 키워드 규칙, 한 글이 여러 주제면 모두)."""
    a, b = _utc_range(start, end)
    qs = db.scalars(select(BookingQuestion).join(BookingRequest, BookingRequest.id == BookingQuestion.request_id).where(
        BookingRequest.tenant_id == tenant_id, BookingQuestion.created_at >= a, BookingQuestion.created_at < b))
    c = Counter(t for q in qs for t in classify(q.text_original, q.text_translated))
    return [{"topic": t, "n": c[t]} for t in sorted(c, key=lambda t: (-c[t], TOPICS.index(t)))]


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


REVENUE_MAX_MONTHS = 24
SHARE_MIN_VIEWS = 30  # 조회 30회 미만이면 비율 숨김 (dashboard-integration.md 5-2)
SHARE_MIN_PEERS = 3  # 비교 집단에서 우리를 뺀 병원이 3곳 미만이면 숨김 — 우리 숫자(홈 KPI)와 비율로 그 병원 숫자가 계산됨 (11/30 검토, 5-1)


def _month_start_utc(y: int, m: int) -> datetime:
    return datetime(y, m, 1, tzinfo=KST).astimezone(timezone.utc)


def revenue(db: Session, tenant_id: uuid.UUID, months: int, today: date) -> dict:
    """결제 확인(paid)된 요청의 결제 금액 합·건수를 방문 월(확정 일시의 한국 날짜)별로. 이번 달 포함 months개, 없는 달 0."""
    keys: list[tuple[int, int]] = []
    y, m = today.year, today.month
    for _ in range(months):
        keys.append((y, m))
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    keys.reverse()
    total: Counter[str] = Counter()
    count: Counter[str] = Counter()
    rows = db.execute(select(BookingRequest.confirmed_slot, BookingRequest.paid_amount).where(
        BookingRequest.tenant_id == tenant_id, BookingRequest.status == "paid",
        BookingRequest.confirmed_slot >= _month_start_utc(*keys[0])))
    for slot, amount in rows:
        k = _aware(slot).astimezone(KST).strftime("%Y-%m")
        total[k] += amount or 0
        count[k] += 1
    return {"months": [{"month": f"{y:04d}-{m:02d}", "revenue": total[f"{y:04d}-{m:02d}"], "count": count[f"{y:04d}-{m:02d}"]}
                       for y, m in keys]}


def _pct(part: int, whole: int, minimum: int) -> float | None:
    return round(part / whole * 100, 1) if whole >= minimum and whole > 0 else None


def share(db: Session, tenant_id: uuid.UUID, start: date, end: date, dept: str | None) -> dict:
    """메디대구 전체 중 우리 병원 비율 (비율만 — 다른 병원 숫자·순위는 응답에 넣지 않음, dashboard-integration.md 5-1)."""
    from modules.hospital.models import HospitalDepartment

    hospital_id = db.scalar(select(Tenant.hospital_id).where(Tenant.id == tenant_id))
    by_hospital = pageview.count_views_by_hospital(db, start, end)
    mine = by_hospital.get(hospital_id, 0)
    a, b = _utc_range(start, end)
    req_by_tenant = dict(db.execute(select(BookingRequest.tenant_id, func.count()).where(
        BookingRequest.created_at >= a, BookingRequest.created_at < b).group_by(BookingRequest.tenant_id)).all())
    all_requests, my_requests = sum(req_by_tenant.values()), req_by_tenant.get(tenant_id, 0)
    enough = lambda counts, me: sum(1 for k, n in counts if k != me and n > 0) >= SHARE_MIN_PEERS  # noqa: E731
    my_depts = list(db.scalars(select(HospitalDepartment.dept_code).where(
        HospitalDepartment.hospital_id == hospital_id).order_by(HospitalDepartment.dept_code)))
    chosen = dept if dept in my_depts else (my_depts[0] if my_depts else None)
    dept_views = None
    if chosen:
        peers = set(db.scalars(select(HospitalDepartment.hospital_id).where(HospitalDepartment.dept_code == chosen)))
        group = [(h, n) for h, n in by_hospital.items() if h in peers]
        dept_views = _pct(mine, sum(n for _, n in group), SHARE_MIN_VIEWS) if enough(group, hospital_id) else None
    out = {
        "period": _period_out(start, end),
        "dept": chosen,
        "views": _pct(mine, sum(by_hospital.values()), SHARE_MIN_VIEWS) if enough(by_hospital.items(), hospital_id) else None,
        "requests": _pct(my_requests, all_requests, SMALL_N) if enough(req_by_tenant.items(), tenant_id) else None,
        "deptViews": dept_views,
    }
    out["suppressed"] = [k for k in ("views", "requests", "deptViews") if out[k] is None]
    return out


def _thread_tags(db: Session, tenant_id: uuid.UUID, start: date, end: date) -> tuple[list, Counter]:
    from modules.aftercare.models import AftercareThread

    a, b = _utc_range(start, end)
    threads = list(db.scalars(select(AftercareThread).where(
        AftercareThread.tenant_id == tenant_id, AftercareThread.created_at >= a, AftercareThread.created_at < b)))
    return threads, Counter(tag for th in threads for tag in dict.fromkeys(th.tags or []))


def aftercare(db: Session, tenant_id: uuid.UUID, start: date, end: date) -> dict:
    """사후관리 탭: 대화 태그별 수(이번·지난 기간) · 환자 첫 글 → 첫 병원 답 (진료시간 기준 분 평균, 3건 미만 숨김)."""
    from modules.aftercare.models import AftercareMessage

    threads, now = _thread_tags(db, tenant_id, start, end)
    _, prev = _thread_tags(db, tenant_id, *_prev(start, end))
    keywords = [{"tag": t, "now": now[t], "prev": prev[t]}
                for t in sorted(set(now) | set(prev), key=lambda t: (-now[t], -prev[t], t))]
    hospital_id = db.scalar(select(Tenant.hospital_id).where(Tenant.id == tenant_id))
    week = week_hours(db, hospital_id)
    msgs: dict[uuid.UUID, list] = defaultdict(list)
    if threads:
        for msg in db.scalars(select(AftercareMessage).where(AftercareMessage.thread_id.in_([t.id for t in threads]))
                              .order_by(AftercareMessage.created_at)):
            msgs[msg.thread_id].append(msg)
    mins = []
    for th in threads:
        first = next((x for x in msgs[th.id] if x.sender == "patient"), None)
        reply = first and next((x for x in msgs[th.id] if x.sender == "staff" and x.created_at > first.created_at), None)
        if reply:
            mins.append(clinic_minutes(_aware(first.created_at), _aware(reply.created_at), week))
    avg = round(sum(mins) / len(mins)) if len(mins) >= SMALL_AVG else None
    suppressed = [] if avg is not None else ["firstReply"]
    sat = _satisfaction(db, tenant_id, start, end)
    if sat["avg"] is None:
        suppressed.append("satisfaction")
    return {"period": _period_out(start, end), "keywords": keywords, "firstReply": {"avgMin": avg, "n": len(mins)},
            "satisfaction": sat, "suppressed": suppressed}


def _satisfaction(db: Session, tenant_id: uuid.UUID, start: date, end: date) -> dict:
    """기간 안 낸 만족도 (11/30 B·C 묶음): 평균(소수 1자리)·응답 수·칩 (4~5점 = 좋았던 점, 1~3점 = 아쉬운 점).
    3건 미만이면 평균과 칩을 숨김 — 누가 무엇을 골랐는지 짐작되지 않게.
    기간은 걸친 달 전체로 묶음 (11/30 코드 검증): 하루씩 범위를 바꿔 빼면 한 명의 별점·칩이 나와서.
    대시보드는 늘 "이번 달"로 부름. 남은 한계: 진행 중인 달을 매일 보면 하루 사이 늘어난 1건은 여전히 짐작 가능"""
    first = start.replace(day=1)
    last = (end.replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    a, b = _utc_range(first, last)
    rows = db.execute(select(Satisfaction.score, Satisfaction.tags)
                      .join(BookingRequest, BookingRequest.id == Satisfaction.request_id)
                      .where(BookingRequest.tenant_id == tenant_id, Satisfaction.created_at >= a, Satisfaction.created_at < b)).all()
    if len(rows) < SMALL_AVG:
        return {"avg": None, "n": len(rows), "good": [], "bad": []}
    good = Counter(t for score, tags in rows if score >= 4 for t in tags or [])
    bad = Counter(t for score, tags in rows if score <= 3 for t in tags or [])

    def ranked(c: Counter) -> list[dict]:
        return [{"tag": t, "n": c[t]} for t in sorted(c, key=lambda t: (-c[t], SAT_TAGS.index(t) if t in SAT_TAGS else 99, t))]

    return {"avg": round(sum(score for score, _ in rows) / len(rows), 1), "n": len(rows), "good": ranked(good), "bad": ranked(bad)}
