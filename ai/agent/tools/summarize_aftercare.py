"""사후관리 대화 요약·키워드 (병원 직원용, 12/1). 대시보드에서 직원이 [AI 요약]을 누르면 백엔드(modules/agent/assist.py)가 부른다.

- 결과는 대화의 `summary`(한 줄)와 `tags`(키워드, 직원이 붙인 태그 뒤에 더함)에 저장 → 목록·"반복 키워드" 통계에 쓰임
- 글은 개인정보를 가린 뒤 보낸다. 번역(해외 LLM) 동의 확인은 부르는 쪽이 한다
- 의료 판단 없이 "환자가 무엇을 물었나"만 정리 (프롬프트: ai/agent/prompts/hospital.py)
- LLM 실패·JSON이 아님·요약이 비면 None
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any

from ai.agent.prompts.hospital import AFTERCARE_SUMMARY_SYSTEM
from ai.llm import safety

log = logging.getLogger(__name__)

MAX_MESSAGES = 30  # 최근 글만
MAX_MESSAGE_CHARS = 500
MAX_SUMMARY_CHARS = 80
MAX_KEYWORDS = 3
MAX_KEYWORD_CHARS = 15
_JSON = re.compile(r"\{.*\}", re.DOTALL)
_HANGUL = re.compile(r"[가-힣]")  # 키워드는 한국어만 (12/1): 한글이 하나도 없으면 뺌 — 통계에 redness·紅腫가 따로 세지지 않게


@dataclass
class AftercareSummary:
    summary: str
    keywords: list[str]


def parse_summary(text: str | None) -> AftercareSummary | None:
    m = _JSON.search(text or "")
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return None
    summary = str(data.get("summary") or "").strip()[:MAX_SUMMARY_CHARS].strip() if isinstance(data, dict) else ""
    if not summary:
        return None
    keywords: list[str] = []
    for k in data.get("keywords") or []:
        if isinstance(k, str) and 0 < len(k.strip()) <= MAX_KEYWORD_CHARS and _HANGUL.search(k) and k.strip() not in keywords:
            keywords.append(k.strip())
    return AftercareSummary(summary, keywords[:MAX_KEYWORDS])


def summarize_aftercare(
    llm: Any, messages: list[tuple[str, str]], *, resolved: bool = False, tenant_id: str | None = None,
) -> AftercareSummary | None:
    """messages = [(sender, text)] 오래된 순. sender는 "patient" 또는 병원 쪽. 환자 글은 한국어 번역이 있으면 번역을 넘길 것."""
    lines = []
    for sender, text in messages[-MAX_MESSAGES:]:
        # 줄바꿈을 한 칸으로 → 글 안에서 "병원: …"·"[상태] 해결됨" 줄을 흉내 낼 수 없게 (12/3, LLM01)
        text = " ".join(safety.neutralize_sections((text or "").strip()[:MAX_MESSAGE_CHARS]).split())
        text = safety.mask_pii(text)[0]
        if any(c.isalpha() for c in text):  # 사진만(📷)·빈 글은 뺌
            lines.append(f"{'환자' if sender == 'patient' else '병원'}: {text}")
    if not lines:
        return None
    user = "[대화 (오래된 순)]\n" + "\n".join(lines) + f"\n[상태] {'해결됨' if resolved else '진행 중'}"
    try:
        res = llm.chat(
            [{"role": "system", "content": AFTERCARE_SUMMARY_SYSTEM}, {"role": "user", "content": user}],
            service="aftercare_summary", tenant_id=tenant_id, temperature=0,
        )
    except Exception as e:  # noqa: BLE001
        log.warning("사후관리 요약 실패: %s", type(e).__name__)
        return None
    return parse_summary(res.text)
