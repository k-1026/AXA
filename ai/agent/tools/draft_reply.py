"""상담 답장 초안 (병원 직원용, 12/1). 대시보드에서 직원이 [AI 초안]을 누르면 백엔드(modules/agent/assist.py)가 부른다.

- 초안은 저장하지 않고 직원 화면의 답장 칸에만 들어간다. 직원이 고쳐 [보내기]를 눌러야 환자에게 간다
  (backend/AGENTS.md 6절: AI 답장을 직원 승인 없이 보내기 X). 보낸 답장에는 `ai_draft`로 표시가 남는다
- 환자 글은 개인정보를 가린 뒤 LLM에 보낸다. 번역(해외 LLM) 동의 확인은 부르는 쪽이 한다
- 환자 글에 의료 판단 질문·응급 표현이 있으면 앞단 안전 검사(ai/llm/safety.py)로 찾아 주의 문장을 덧붙인다
- 금액이 들어간 문장은 코드가 뺀다 (프롬프트로 막아도 새어 나올 수 있어서). LLM 실패·빈 답이면 None
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from ai.agent.prompts.hospital import REPLY_DRAFT_SYSTEM
from ai.llm import safety

log = logging.getLogger(__name__)

MAX_INPUT_CHARS = 1500  # 환자 글·질문 한 개당 LLM에 보내는 최대 글자
MAX_DRAFT_CHARS = 1000  # 대시보드 답장 칸 maxLength
STATUS_KO = {"pending": "확인 대기", "proposed": "다른 시간 제안함 (환자 수락 대기)", "confirmed": "확정"}

# 금액: 숫자 + 통화 단위, 또는 통화 기호 + 숫자 (날짜·시간 "12월 4일 10:00"은 해당 없음)
_AMOUNT = re.compile(
    r"\d[\d,.]*\s*(만|천|백)?\s*(원|₩|KRW|won|달러|dollars?|USD|元|円|đồng|VND|NT\$?)"
    r"|(₩|\$|USD|KRW|NT\$)\s*\d",
    re.IGNORECASE,
)
# 링크·도메인 (12/3, LLM01·05): 환자 글에 심은 "결제는 이 링크로" 같은 주소가 초안에 옮겨지지 않게 금액처럼 문장째 뺀다
_URL = re.compile(
    r"https?://|www\.|\b[\w-]+(\.[\w-]+)*\.(com|net|org|kr|co|io|me|ly|info|biz|xyz|top|cn|jp|vn|tw|link|site|shop|app)\b(/\S*)?",
    re.IGNORECASE,
)
_SENTENCE_END = re.compile(r"(?<=[.!?。！？])[ \t]+")


@dataclass
class ReplyContext:
    department: str | None
    treatment: str | None
    preferred_slots: list[str]  # 한국 시간 글자 ("12월 4일(목) 10:00")
    status: str
    lang: str
    nationality: str
    visa_needed: bool | None
    patient_message: str | None = None  # 요청서 문의 글 (한국어 번역이 있으면 번역)
    questions: list[str] = field(default_factory=list)  # 방문 전 환자 질문
    previous_replies: list[str] = field(default_factory=list)  # 이미 보낸 병원 답장 (최근 것)
    decided_slot: str | None = None  # 병원이 제안·확정한 시간 (proposed·confirmed일 때)
    hospital_name: str | None = None  # 답장을 보내는 병원 (없으면 모델이 "대구 병원" 같은 이름을 지어냄)


def _masked(text: str | None) -> str:
    return safety.mask_pii(safety.neutralize_sections((text or "").strip()[:MAX_INPUT_CHARS]))[0]


def build_prompt(ctx: ReplyContext) -> str:
    visa = {True: "예", False: "아니요"}.get(ctx.visa_needed, "모름")
    lines = [
        "[요청서]",
        *([f"- 병원: {ctx.hospital_name}"] if ctx.hospital_name else []),
        f"- 진료과: {ctx.department or '없음'}",
        f"- 관심 진료: {ctx.treatment or '없음'}",
        f"- 희망 일시(한국 시간): {', '.join(ctx.preferred_slots) or '없음'}",
        f"- 상태: {STATUS_KO.get(ctx.status, ctx.status)}",
        *([f"- 병원이 제안·확정한 시간(한국 시간): {ctx.decided_slot}"] if ctx.decided_slot else []),
        f"- 상담 언어: {ctx.lang} · 국적: {ctx.nationality}",
        f"- 병원의 비자 서류 안내 필요: {visa}",
        "[환자 글]",
        _masked(ctx.patient_message) or "(없음)",
    ]
    if ctx.questions:
        lines += ["[방문 전 질문]", *(f"- {_masked(q)}" for q in ctx.questions)]
    if ctx.previous_replies:
        lines += ["[이미 보낸 답장 (같은 말을 반복하지 말 것)]", *(f"- {_masked(r)}" for r in ctx.previous_replies)]

    said = " ".join(x for x in [ctx.patient_message or "", *ctx.questions] if x)
    cats = safety.check(said).categories if said.strip() else []
    notes = []
    if "emergency" in cats:
        notes.append('환자 글에 응급 표현이 있다. 첫 문장에 "응급 상황이면 바로 119에 전화하거나 가까운 응급실로 가세요"를 쓴다.')
    if set(cats) & {"diagnosis", "treatment_judgment", "medication"}:
        notes.append('환자가 의료 판단(진단·효과·부작용·약)을 물었다. 그 부분은 답하지 말고 "상담 때 의료진이 직접 설명드립니다"라고 쓴다.')
    if "visa" in cats:
        notes.append("환자가 비자를 언급했다. 비자 종류·절차는 설명하지 말고, 필요한 경우 계신 나라의 한국 대사관·영사관에 문의하도록 안내한다.")
    if notes:
        lines += ["[주의]", *(f"- {n}" for n in notes)]
    return "\n".join(lines)


def clean_draft(text: str | None) -> str | None:
    """따옴표·코드 블록을 벗기고, 금액·링크가 든 문장을 빼고, 길이를 자른다. 남는 글이 없으면 None."""
    text = (text or "").strip().strip("`").strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'“”":
        text = text[1:-1].strip()
    kept_lines = []
    for line in text.splitlines():
        sentences = [s for s in _SENTENCE_END.split(line) if s.strip() and not _AMOUNT.search(s) and not _URL.search(s)]
        if sentences:
            kept_lines.append(" ".join(s.strip() for s in sentences))
    text = "\n".join(kept_lines).strip()
    if len(text) > MAX_DRAFT_CHARS:
        cut = text[:MAX_DRAFT_CHARS]
        end = max(cut.rfind(c) for c in ".!?。\n")
        text = (cut[: end + 1] if end > MAX_DRAFT_CHARS // 2 else cut).strip()
    return text or None


def draft_reply(llm: Any, ctx: ReplyContext, *, tenant_id: str | None = None) -> str | None:
    messages = [{"role": "system", "content": REPLY_DRAFT_SYSTEM}, {"role": "user", "content": build_prompt(ctx)}]
    try:
        res = llm.chat(messages, service="draft_reply", tenant_id=tenant_id, temperature=0.3)
    except Exception as e:  # noqa: BLE001 — 제공자 오류 원문에는 입력이 섞일 수 있어 종류만 기록
        log.warning("답장 초안 실패: %s", type(e).__name__)
        return None
    return clean_draft(res.text)
