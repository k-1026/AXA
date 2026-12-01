"""병원용 사후관리 API (B). 모든 경로는 직원 토큰의 tenant_id로만 조회."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from core.db import get_db
from core.errors import AppError
from core.security import StaffPrincipal, current_staff
from modules.aftercare import service
from modules.agent import assist
from modules.audit import service as audit
from modules.media import service as media

router = APIRouter(prefix="/tenant/aftercare", tags=["tenant"])

Db = Annotated[Session, Depends(get_db)]
Staff = Annotated[StaffPrincipal, Depends(current_staff)]


class MessageOut(BaseModel):
    id: int
    sender: str
    text_original: str
    text_translated: str | None
    has_photo: bool
    attachments: list[dict] = []  # [{kind, name, url(1시간)}] — A 추가 (Storage, B 확인)
    created_at: datetime


class ThreadOut(BaseModel):
    id: uuid.UUID
    request_id: uuid.UUID
    status: str
    tags: list[str]
    summary: str | None
    lang: str
    nationality: str
    treatment: str | None
    visited_slot: datetime | None
    last_message_at: datetime
    last_message: str | None = None
    unanswered: int = 0
    messages: list[MessageOut] | None = None


class ReplyIn(BaseModel):
    text: str


class ThreadUpdate(BaseModel):
    status: str | None = None
    tags: list[str] | None = None


def _tenant(staff: StaffPrincipal) -> uuid.UUID:
    try:
        return uuid.UUID(staff.tenant_id)
    except ValueError:
        raise AppError(401, "auth.required", "로그인이 필요합니다")


def _messages(messages) -> list[MessageOut]:
    files = media.attachments_out(messages)
    return [MessageOut.model_validate(m, from_attributes=True).model_copy(update={"attachments": files.get(m.id, [])})
            for m in messages]


def _out(thread, req, last=None, unanswered=0, messages=None) -> ThreadOut:
    return ThreadOut(
        id=thread.id, request_id=thread.request_id, status=thread.status, tags=thread.tags or [],
        summary=thread.summary, lang=req.lang, nationality=req.nationality, treatment=req.treatment,
        visited_slot=req.confirmed_slot, last_message_at=thread.last_message_at,
        last_message=last.text_original if last else None, unanswered=unanswered,
        messages=_messages(messages) if messages is not None else None,
    )


@router.get("", response_model=list[ThreadOut])
def list_threads(db: Db, staff: Staff, status: str | None = None):
    # 목록에도 대화마다 마지막 글(건강정보일 수 있음)이 보여 열람 기록을 남김 (결정 24, 11/30 코드 검증).
    # 목록을 만들기 전에 기록·commit (목록 계산 중 바뀐 값이 같이 저장되지 않게)
    audit.log_and_commit(db, _tenant(staff), staff.staff_id, "aftercare.list", "aftercare_threads")
    return [_out(r["thread"], r["request"], r["last"], r["unanswered"]) for r in service.tenant_list(db, _tenant(staff), status)]


@router.get("/{thread_id}", response_model=ThreadOut)
def get_thread(thread_id: uuid.UUID, db: Db, staff: Staff):
    thread, req, msgs = service.tenant_messages(db, _tenant(staff), thread_id)
    audit.log_and_commit(db, _tenant(staff), staff.staff_id, "aftercare.view", f"aftercare_thread:{thread_id}")
    return _out(thread, req, messages=msgs)


@router.post("/{thread_id}/messages", response_model=ThreadOut)
def reply(thread_id: uuid.UUID, data: ReplyIn, db: Db, staff: Staff):
    service.tenant_reply(db, _tenant(staff), staff.staff_id, thread_id, data.text)
    thread, req, msgs = service.tenant_messages(db, _tenant(staff), thread_id)
    audit.log_and_commit(db, _tenant(staff), staff.staff_id, "aftercare.reply", f"aftercare_thread:{thread_id}")
    return _out(thread, req, messages=msgs)


@router.post("/{thread_id}/summary", response_model=ThreadOut)
def summarize(thread_id: uuid.UUID, db: Db, staff: Staff):
    """AI 요약·키워드 (12/1, 직원이 누를 때). 요약은 summary에, 키워드는 tags 뒤에 더함.
    번역 동의가 없으면 422 consent.required, 사진만 있으면 422 validation, LLM 실패 503 agent.unavailable"""
    assist.aftercare_summary(db, _tenant(staff), thread_id)
    thread, req, msgs = service.tenant_messages(db, _tenant(staff), thread_id)
    audit.log_and_commit(db, _tenant(staff), staff.staff_id, "aftercare.summary", f"aftercare_thread:{thread_id}")
    return _out(thread, req, messages=msgs)


@router.patch("/{thread_id}", response_model=ThreadOut)
def update_thread(thread_id: uuid.UUID, data: ThreadUpdate, db: Db, staff: Staff):
    service.tenant_update(db, _tenant(staff), thread_id, data.status, data.tags)
    thread, req, msgs = service.tenant_messages(db, _tenant(staff), thread_id)
    # 응답에 전체 메시지가 들어가므로 열람 기록 (11/30 코드 검증 — 전엔 PATCH로 기록 없이 볼 수 있었음)
    audit.log_and_commit(db, _tenant(staff), staff.staff_id, "aftercare.update", f"aftercare_thread:{thread_id}")
    return _out(thread, req, messages=msgs)
