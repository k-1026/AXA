"""챗봇 API (7b). 모두 환자 로그인 필요 (결정: 챗봇은 로그인한 사람만, docs/plan-step7-chat-api.md 1절 4번)."""

import json
import logging
import queue
import threading
from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ai.agent.core.orchestrator import ChatLLM
from ai.agent.schemas import ChatResponse
from ai.agent.service import RateLimiter
from ai.llm.config import get_settings as llm_settings
from core.db import get_db
from core.errors import AppError
from core.security import PatientPrincipal, current_patient, patient_uuid
from modules.chatbot import service
from modules.chatbot.schemas import AskRequest, MessageOut, SessionDetail, SessionOut

log = logging.getLogger(__name__)

router = APIRouter(prefix="/chatbot", tags=["chatbot"])

Db = Annotated[Session, Depends(get_db)]
Me = Annotated[PatientPrincipal, Depends(current_patient)]
Llm = Annotated[ChatLLM, Depends(service.get_llm)]
Limiter = Annotated[RateLimiter, Depends(service.get_limiter)]


@router.post("/ask", response_model=ChatResponse)
def ask(data: AskRequest, db: Db, me: Me, llm: Llm, limiter: Limiter):
    """메시지 → 답 + 카드. session_id가 없으면 새 대화. 남의 대화 id면 404 not_found, 너무 잦으면 429 rate_limited,
    모든 LLM이 실패하면 503 chatbot.unavailable."""
    return service.ask(db, llm, limiter, patient_uuid(me), data.session_id, data.message, data.language)


@router.post("/ask/stream")
def ask_stream(data: AskRequest, db: Db, me: Me, llm: Llm, limiter: Limiter) -> StreamingResponse:
    """`/ask`와 같은 일 + 진행 상태를 한 줄씩 흘려 보낸다 (NDJSON, 12/1 챗봇 체감 속도).

    한 줄 = JSON 하나. 순서: `{"type":"status","step":"thinking"}` → 도구를 부를 때마다 `{"type":"status","step":<도구 이름>}`
    (번역이면 `"translate"`) → 답 글 조각 `{"type":"delta","text"}` · 조각 지우기 `{"type":"reset"}`(도구 호출·번역·재시도 전)
    → 마지막에 `{"type":"done","response":<ChatResponse>}` 또는 `{"type":"error","status","code","message","detail"}`.
    done의 text가 최종 글 (조각을 이어 붙인 것과 다를 수 있음). 조각은 `LLM_STREAM_TEXT=false`면 보내지 않음.
    로그인(401)·본문 형식(422)은 흐름 전에 보통 HTTP 에러로, 그 밖의 에러(404·429·503 등)는 HTTP 200 안의 error 줄로 온다.
    도구 인자·결과·대화 글은 status에 넣지 않는다. 서버가 스트리밍을 못 하면 마지막에 한꺼번에 와도 결과는 같다."""
    events: queue.Queue[dict[str, Any] | None] = queue.Queue()
    patient_id = patient_uuid(me)
    stream_text = llm_settings().llm_stream_text

    def text_piece(piece: str | None) -> None:
        events.put({"type": "reset"} if piece is None else {"type": "delta", "text": piece})

    def work() -> None:
        try:
            res = service.ask(db, llm, limiter, patient_id, data.session_id, data.message, data.language,
                              on_progress=lambda step: events.put({"type": "status", "step": step}),
                              on_text=text_piece if stream_text else None)
            events.put({"type": "done", "response": res.model_dump(mode="json")})
        except AppError as e:
            events.put({"type": "error", "status": e.status_code, "code": e.code, "message": e.message, "detail": e.detail})
        except Exception as e:  # noqa: BLE001 — 흐름이 이미 시작돼 HTTP 500으로 못 바꿈 → 같은 형식의 error 줄
            log.error("chatbot stream failed: %s", type(e).__name__)  # 메시지에 개인정보가 있을 수 있어 종류만
            events.put({"type": "error", "status": 500, "code": "internal", "message": "internal", "detail": {}})
        finally:
            events.put(None)

    def lines() -> Iterator[str]:
        yield json.dumps({"type": "status", "step": "thinking"}) + "\n"  # 헤더·첫 줄을 바로 보내 화면이 기다림을 표시
        worker = threading.Thread(target=work, daemon=True)  # DB 세션은 이 스레드만 쓴다 (lines는 큐만 읽음)
        worker.start()
        while (event := events.get()) is not None:
            yield json.dumps(event, ensure_ascii=False) + "\n"
        worker.join()

    return StreamingResponse(lines(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(db: Db, me: Me, limit: Annotated[int, Query(ge=1, le=service.LIST_LIMIT_MAX)] = service.LIST_LIMIT_MAX):
    """내 지난 대화 목록 (마지막 대화가 최근인 순). 30일 지난 대화는 정리 작업이 지운다."""
    return service.list_sessions(db, patient_uuid(me), limit)


@router.get("/sessions/{session_id}", response_model=SessionDetail)
def get_session(session_id: str, db: Db, me: Me):
    """한 대화의 메시지(개인정보를 가린 글만, 오래된 순). 카드는 저장하지 않아 없음. 남의 대화면 404."""
    return service.get_session(db, patient_uuid(me), session_id)


@router.post("/sessions/{session_id}/booking-sent", response_model=MessageOut)
def note_booking_sent(session_id: str, db: Db, me: Me, language: Annotated[str | None, Query(max_length=16)] = None):
    """챗봇에서 넘어가 예약 화면에서 신청을 보낸 뒤 부름 (12/2): 그 대화에 \"예약 신청을 보냈어요 … 확정되면 알림\" 고정 문구를 저장하고 돌려줌.
    글은 서버가 만든다 (방금 10분 안에 보낸 내 확인 대기 요청 기준, AI 생성 아님 → refused=true). 같은 안내가 있으면 다시 넣지 않음.
    남의 대화·방금 보낸 요청이 없으면 404 not_found. language = 화면 언어(없으면 대화 언어)."""
    return service.note_booking_sent(db, patient_uuid(me), session_id, language)


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: str, db: Db, me: Me) -> Response:
    """대화 삭제 버튼. 없거나 남의 대화면 404 not_found."""
    service.delete_session(db, patient_uuid(me), session_id)
    return Response(status_code=204)
