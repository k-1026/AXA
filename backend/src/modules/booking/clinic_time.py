"""진료시간 기준 분 계산 (대시보드 집계용, 11/30 — docs/대시보드-A-집계-설계-2026-11-30.md 5-2·5-3).

- 화면 `dashboard/features/analytics/waitTime.tsx`의 `clinicMinutes`와 같은 규칙: 한국 시간, 요일별 진료 구간에서 점심을 뺌, 최대 60일
- 병원이 고친 진료시간(`tenants.hospital_info`)이 있으면 그 값 (12/3)
- 병원 진료시간(`hospital_hours`)에 진료(`open`)인 날이 하나도 없으면 화면과 같은 가정값(평일 09:00~18:00 · 점심 12:30~13:30)
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.hospital.models import HospitalHours
from modules.tenant import service as tenant_service

KST = ZoneInfo("Asia/Seoul")
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
MAX_DAYS = 60


@dataclass(frozen=True)
class DayHours:
    open: time
    close: time
    lunch: tuple[time, time] | None


Week = dict[int, DayHours | None]  # 0=월 … 6=일, None = 진료 안 함

_WEEKDAY = DayHours(time(9), time(18), (time(12, 30), time(13, 30)))
FALLBACK_WEEK: Week = {i: (_WEEKDAY if i < 5 else None) for i in range(7)}


def week_hours(db: Session, hospital_id: int) -> Week:
    # 병원이 '마이 병원'에서 진료시간을 고쳤으면 그 값 (12/3), 아니면 공공데이터
    rows = tenant_service.edited_days(db, hospital_id) or {
        h.day: h for h in db.scalars(select(HospitalHours).where(HospitalHours.hospital_id == hospital_id))}
    week: Week = {}
    for i, d in enumerate(DAYS):
        h = rows.get(d)
        if h is None or h.state != "open" or h.open_time is None or h.close_time is None:
            week[i] = None
            continue
        lunch = (h.lunch_start, h.lunch_end) if h.lunch_start and h.lunch_end else None
        week[i] = DayHours(h.open_time, h.close_time, lunch)
    return week if any(week.values()) else FALLBACK_WEEK


def _overlap(a0: datetime, a1: datetime, b0: datetime, b1: datetime) -> float:
    return max(0.0, (min(a1, b1) - max(a0, b0)).total_seconds())


def clinic_minutes(start: datetime, end: datetime, week: Week) -> int:
    """[start, end) 중 진료시간(점심 제외)인 분 (한국 시간). start >= end면 0."""
    a, b = start.astimezone(KST), end.astimezone(KST)
    if a >= b:
        return 0
    seconds = 0.0
    day: date = a.date()
    for _ in range(MAX_DAYS):
        if day > b.date():
            break
        h = week.get(day.weekday())
        if h is not None:
            d0, d1 = datetime.combine(day, h.open, KST), datetime.combine(day, h.close, KST)
            seconds += _overlap(a, b, d0, d1)
            if h.lunch:
                l0, l1 = datetime.combine(day, h.lunch[0], KST), datetime.combine(day, h.lunch[1], KST)
                seconds -= _overlap(max(a, d0), min(b, d1), l0, l1) if max(a, d0) < min(b, d1) else 0.0
        day += timedelta(days=1)
    return int(seconds // 60)


def is_clinic_time(ts: datetime, week: Week) -> bool:
    t = ts.astimezone(KST)
    h = week.get(t.weekday())
    if h is None or not (h.open <= t.time() < h.close):
        return False
    return not (h.lunch and h.lunch[0] <= t.time() < h.lunch[1])
