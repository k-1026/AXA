"""11/30 코드 검증: 희망 날짜가 모두 지난 요청 정리 (계약 2절 expired = 시스템이 바꿈 — 그런 코드가 없었음).

- 지난 대기·제안 요청이 '처리 전 5건'에 계속 잡혀 새 요청이 409 booking.too_many였음
- 지난 제안 시간을 환자가 수락하면 과거 시각으로 확정됐음
- 매시간 도는 /maintenance/reminders에서 지난 요청을 expired로 (환자에게 알림)
"""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.orm import Session

from core.errors import AppError
from modules.booking import service
from modules.booking.models import BookingEvent
from test_booking_tenant import _data, _patient, _tenant

PAST = "2026-11-02T01:00:00Z"


def _future(days: int = 10) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).replace(hour=1, minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


def test_past_open_requests_do_not_count_toward_the_limit(db):
    p = _patient(db)
    for i in range(5):  # 희망 날짜가 다 지난 대기 요청 5건
        t = _tenant(db, f"병원{i}", 9001 + i)
        service.create_request(db, p.id, t.id, _data(preferred_slots=[f"2026-11-0{2 + i}T01:00:00Z"]))
    t = _tenant(db, "새 병원", 9010)
    req = service.create_request(db, p.id, t.id, _data(preferred_slots=[_future()]))
    assert req.status == "pending"


def test_expire_due_marks_past_pending_and_proposed_as_expired(db):
    p, t, t2 = _patient(db), _tenant(db), _tenant(db, "다른 병원", 9002)
    old = service.create_request(db, p.id, t.id, _data(preferred_slots=[PAST]))
    proposed = service.create_request(db, p.id, t2.id, _data(preferred_slots=[_future(12)]))
    service.staff_act(db, t2.id, "s", proposed.id, "propose", datetime(2026, 11, 3, 2, tzinfo=timezone.utc))
    alive = service.create_request(db, p.id, t.id, _data(preferred_slots=[_future()]))
    assert service.expire_due(db) == 2
    for r in (old, proposed, alive):
        db.refresh(r)
    assert (old.status, proposed.status, alive.status) == ("expired", "expired", "pending")
    ev = db.query(BookingEvent).filter_by(request_id=old.id, to_status="expired").one()
    assert ev.actor_type == "system"


def test_accepting_a_past_proposal_is_refused(db):
    p, t = _patient(db), _tenant(db)
    req = service.create_request(db, p.id, t.id, _data(preferred_slots=[_future()]))
    service.staff_act(db, t.id, "s", req.id, "propose", datetime(2026, 11, 3, 2, tzinfo=timezone.utc))
    with pytest.raises(AppError) as e:
        service.patient_accept(db, p.id, req.id)
    assert e.value.status_code == 409 and e.value.code == "booking.invalid_transition"
    db.refresh(req)
    assert req.status == "proposed"


# 12/3 사용자 결정: 상대가 2일(48시간) 안에 답하지 않으면 만료 (희망·제안 시간이 남아 있어도)
# 기준 = 지금 상태가 된 시각 (대기 = 요청·다시 요청한 때, 제안 = 병원이 시간을 제안한 때)


def test_pending_without_hospital_answer_for_48h_expires(db):
    p, t = _patient(db), _tenant(db)
    req = service.create_request(db, p.id, t.id, _data(preferred_slots=[_future(10)]))
    now = datetime.now(timezone.utc)
    assert service.expire_due(db, now + timedelta(hours=47)) == 0
    db.refresh(req)
    assert req.status == "pending"
    assert service.expire_due(db, now + timedelta(hours=48, minutes=1)) == 1
    db.refresh(req)
    assert req.status == "expired"
    ev = db.query(BookingEvent).filter_by(request_id=req.id, to_status="expired").one()
    assert (ev.actor_type, ev.reason) == ("system", "no_answer")


def test_proposed_counts_from_proposal_time_not_request_time(db):
    p, t = _patient(db), _tenant(db)
    req = service.create_request(db, p.id, t.id, _data(preferred_slots=[_future(10)]))
    # 요청은 30시간 전, 병원 제안은 방금 → 제안 시각부터 48시간
    db.query(BookingEvent).filter_by(request_id=req.id).update({"created_at": datetime.now(timezone.utc) - timedelta(hours=30)})
    db.commit()
    service.staff_act(db, t.id, "s", req.id, "propose", datetime.fromisoformat(_future(11).replace("Z", "+00:00")))
    now = datetime.now(timezone.utc)
    assert service.expire_due(db, now + timedelta(hours=40)) == 0
    assert service.expire_due(db, now + timedelta(hours=49)) == 1
    db.refresh(req)
    assert req.status == "expired"


def test_confirmed_is_never_expired_by_answer_deadline(db):
    p, t = _patient(db), _tenant(db)
    slot = _future(10)
    req = service.create_request(db, p.id, t.id, _data(preferred_slots=[slot]))
    service.staff_act(db, t.id, "s", req.id, "confirm", datetime.fromisoformat(slot.replace("Z", "+00:00")))
    assert service.expire_due(db, datetime.now(timezone.utc) + timedelta(days=5)) == 0
    db.refresh(req)
    assert req.status == "confirmed"
