"""방문 뒤 만족도 규칙 (11/30 B·C 묶음). 내 요청서 · `visited`·`paid` · 1번만.
점수는 병원 내부용 — 환자 응답에는 '냈는지'(satisfaction_done)만 (compliance: 만족도 공개 X)."""

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.errors import AppError
from modules.booking import service as booking_service
from modules.satisfaction.models import Satisfaction

RATEABLE = ("visited", "paid")


def submit(db: Session, patient_id: uuid.UUID, request_id: uuid.UUID, score: int, tags: list[str]) -> None:
    req = booking_service.get_for_patient(db, patient_id, request_id)  # 남의 것·없는 것은 404
    if req.status not in RATEABLE:
        raise AppError(409, "booking.invalid_transition", "방문 완료 뒤에 남길 수 있어요", {"status": req.status})
    if db.scalar(select(Satisfaction.id).where(Satisfaction.request_id == request_id)) is not None:
        raise AppError(409, "satisfaction.exists", "이미 만족도를 보냈어요")
    db.add(Satisfaction(request_id=request_id, score=score, tags=tags))
    try:
        db.commit()
    except IntegrityError:  # 같은 순간 두 번
        db.rollback()
        raise AppError(409, "satisfaction.exists", "이미 만족도를 보냈어요")


def done_ids(db: Session, request_ids: list[uuid.UUID]) -> set[uuid.UUID]:
    if not request_ids:
        return set()
    return set(db.scalars(select(Satisfaction.request_id).where(Satisfaction.request_id.in_(request_ids))))
