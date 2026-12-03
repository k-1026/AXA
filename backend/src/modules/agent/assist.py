"""병원 쪽 AI (agent 모듈, A 작성, 12/1): 상담 답장 초안 · 사후관리 대화 요약.

- AI 로직·프롬프트는 `ai/agent/tools/draft_reply.py` · `ai/agent/tools/summarize_aftercare.py` · `ai/agent/prompts/hospital.py`.
  여기서는 DB에서 읽고 규칙만 확인한다 (LLM 호출은 `ai/llm/client.py`만, AGENTS.md 6절)
- LLM 클라이언트는 번역과 같은 것(`translate._llm`) → 테스트는 conftest가 None(LLM 없음)으로 바꿈
- 요청서에 번역(해외 LLM) 동의가 있을 때만 → 없으면 422 `consent.required` (번역과 같은 규칙, 결정 25).
  상담 언어가 한국어여도 같다 (LLM 제공자가 해외)
- 건강정보 칸(`health_info`)은 보내지 않는다. 글은 개인정보를 가린 뒤 보낸다 (ai 쪽에서)
- 답장 초안은 저장하지 않는다 → 직원이 고쳐 보내면 `replies.ai_draft = True`로 남음 (AI 답장을 승인 없이 보내기 X)
- LLM이 없거나 실패하면 503 `agent.unavailable`
"""

from __future__ import annotations

import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from ai.agent.tools.draft_reply import ReplyContext, draft_reply
from ai.agent.tools.summarize_aftercare import summarize_aftercare
from core.errors import AppError
from modules.agent import translate

# 직원 화면과 같은 글자 (apps/web-platform/src/dashboard/features/analytics/bookingShared.tsx DEPT·TRT)
DEPT_KO = {"dermatology": "피부과", "plastic": "성형외과", "ophthalmology": "안과", "internal": "내과", "dental": "치과",
           "korean_medicine": "한방"}
TREATMENT_KO = {"laser_toning": "레이저 토닝", "acne_scar": "여드름 흉터", "botox": "보톡스", "melasma": "기미 치료", "filler": "필러",
                "lasik": "라식·라섹", "smile_lasik": "스마일 라식", "cataract": "백내장", "dry_eye": "안구건조증"}
WEEKDAYS = "월화수목금토일"
PREVIOUS_REPLIES = 3  # 초안에 같이 보내는 최근 답장 수 (같은 말 반복 방지)
MAX_TAGS = 10  # aftercare.service.tenant_update와 같음


def _kst(value: str | datetime) -> str:
    """UTC 시각 → "12월 4일(목) 10:00" (한국 시간)."""
    d = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    k = d + timedelta(hours=9)
    return f"{k.month}월 {k.day}일({WEEKDAYS[k.weekday()]}) {k:%H:%M}"


def _require_consent(db: Session, request_id: uuid.UUID) -> None:
    if not translate.allowed(db, request_id):
        raise AppError(422, "consent.required", "번역(해외 LLM) 동의가 없는 요청서는 AI 초안·요약을 쓸 수 없습니다",
                       {"missing": ["overseas_transfer"]})


def _unavailable() -> AppError:
    return AppError(503, "agent.unavailable", "지금은 AI 초안·요약을 만들 수 없습니다. 잠시 뒤 다시 시도해 주세요")


# 병원(tenant)당 AI 초안·요약 호출 상한 (12/3, LLM10). 직원 계정이라 메모리 기준으로 충분 — 인스턴스마다 따로 셈
ASSIST_PER_MINUTE = 20
_calls: dict[uuid.UUID, deque[float]] = defaultdict(deque)
_calls_lock = threading.Lock()


def _check_rate(tenant_id: uuid.UUID) -> None:
    now = time.monotonic()
    with _calls_lock:
        q = _calls[tenant_id]
        while q and q[0] <= now - 60:
            q.popleft()
        if len(q) >= ASSIST_PER_MINUTE:
            raise AppError(429, "rate_limited", "AI 초안·요약을 너무 자주 눌렀습니다. 잠시 뒤 다시 시도하세요",
                           {"retry_after": max(1, int(q[0] + 60 - now) + 1), "limit": "minute"})
        q.append(now)


def reset_rate() -> None:
    """테스트용."""
    with _calls_lock:
        _calls.clear()


def _llm():
    llm = translate._llm()
    if llm is None:
        raise _unavailable()
    return llm


def reply_draft(db: Session, tenant_id: uuid.UUID, request_id: uuid.UUID) -> str:
    from modules.booking import service as booking
    from modules.question import service as questions

    from modules.tenant.models import Tenant

    req = booking.staff_get(db, tenant_id, request_id)  # 다른 병원 요청은 404
    _require_consent(db, req.id)
    _check_rate(tenant_id)
    llm = _llm()
    sent = booking.sent_replies(db, [req.id])[req.id][-PREVIOUS_REPLIES:]
    asked = questions.for_requests(db, [req.id])[req.id]
    ctx = ReplyContext(
        department=DEPT_KO.get(req.department_code, req.department_code),
        treatment=TREATMENT_KO.get(req.treatment, req.treatment) if req.treatment else None,
        preferred_slots=[_kst(s) for s in req.preferred_slots or []],
        status=req.status, lang=req.lang, nationality=req.nationality, visa_needed=req.visa_needed,
        patient_message=req.message_translated or req.message_original,  # 한국어 번역이 있으면 번역
        questions=[q.text_translated or q.text_original for q in asked],
        previous_replies=[r.text_ko for r in sent],
        decided_slot=_kst(req.confirmed_slot) if req.confirmed_slot and req.status in ("proposed", "confirmed") else None,
        hospital_name=getattr(db.get(Tenant, tenant_id), "display_name", None),
    )
    text = draft_reply(llm, ctx, tenant_id=str(tenant_id))
    if not text:
        raise _unavailable()
    return text


def aftercare_summary(db: Session, tenant_id: uuid.UUID, thread_id: uuid.UUID):
    """요약 → thread.summary, 키워드 → thread.tags 뒤에 더함 (직원이 붙인 태그는 앞에 그대로). 실패하면 이전 값 그대로."""
    from modules.aftercare import service as aftercare

    thread, req, msgs = aftercare.tenant_messages(db, tenant_id, thread_id)  # 다른 병원 대화는 404
    _require_consent(db, req.id)
    # 환자 글은 한국어 번역이 있으면 번역, 병원 글은 원문(한국어)
    pairs = [(m.sender, (m.text_translated or m.text_original) if m.sender == "patient" else m.text_original) for m in msgs]
    if not any(any(c.isalpha() for c in text or "") for _, text in pairs):
        raise AppError(422, "validation", "요약할 글이 없습니다 (사진만 있음)", {"errors": [{"loc": ["messages"], "type": "empty"}]})
    _check_rate(tenant_id)
    out = summarize_aftercare(_llm(), pairs, resolved=thread.status == "resolved", tenant_id=str(tenant_id))
    if out is None:
        raise _unavailable()
    thread.summary = out.summary
    tags = list(thread.tags or [])
    thread.tags = (tags + [k for k in out.keywords if k not in tags])[:MAX_TAGS]
    db.commit()
    db.refresh(thread)
    return thread
