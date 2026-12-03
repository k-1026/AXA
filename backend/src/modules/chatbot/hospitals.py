"""챗봇 병원 찾기·상세(`ToolContext.hospitals`)의 백엔드 구현 — 실제 병원 DB를 `hospital.service`로만 읽는다.

결과는 챗봇 카드 형식(`ai/agent/schemas.py` HospitalBrief·HospitalDetailData)에 맞춘 dict.
- 진료과는 카드에 한국어 이름으로 (가상 병원 데이터와 같게), 지역은 "대구" 뺀 구·군 이름
- 응대 언어 정보는 공공데이터에 없음 → `staff_languages = []`, `ai_translation_chat = False` (병원에 확인 안내는 도구가)
- 공개는 등록 병원만 (결정 21, `hospital.service`가 거름) → `registered_only=False`여도 미등록 병원은 안 나옴, 상세는 None
- 상담 요청 가능 = `can_request` (등록 유치의료기관 + 영업 중)
- 조건 맞춤 제안·예약은 **가상 병원만** (2026-11-17 결정, 결정 31): DB의 `is_demo` 병원 중 입점(요청 받기 켬)한 곳.
  응대 언어는 가상 병원 목록 파일(`data/processed/demo/demo_hospitals.json`)의 지어낸 값. 실제 병원은 찾기·상세만
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ai.agent.session_store import JSON
from ai.agent.tools.chat_tools import DEPT_CODES, name_matches
from core.errors import AppError
from modules.hospital import service as hospital_service
from modules.hospital.models import Hospital
from modules.tenant import router as tenant_api
from modules.tenant import service as tenant_service
from modules.tenant.models import Tenant

DEMO_FILE = Path(__file__).resolve().parents[4] / "data" / "processed" / "demo" / "demo_hospitals.json"


@lru_cache
def _demo_extra() -> dict[int, dict]:
    """가상 병원 id → {staff_languages, ai_translation_chat}. 파일이 없으면 빈 값 (언어 정보 없음으로)."""
    try:
        rows = json.loads(DEMO_FILE.read_text(encoding="utf-8"))["hospitals"]
    except (OSError, ValueError, KeyError):
        return {}
    return {h["id"]: {"staff_languages": h.get("staff_languages", []), "ai_translation_chat": h.get("ai_translation_chat", False)}
            for h in rows}

SOURCE_NOTE = "public data (HIRA hospital info service)"
DEPT_KO = {code: ko for ko, code in DEPT_CODES.items()}


def _district(sggu: str | None) -> str:
    return (sggu or "").removeprefix("대구")


def _family(codes: list[str]) -> list[str]:
    """병원 입력 코드 → 챗봇 응대 언어 코드: 중국어는 간체·번체를 나누지 않음(`zh`), 한국어는 뺌."""
    out: list[str] = []
    for c in codes:
        c = "zh" if c.startswith("zh") else c
        if c != "ko" and c not in out:
            out.append(c)
    return out


def _brief(h, langs: dict[int, tuple[list[str], list[str]]] | None = None) -> JSON:
    extra = _demo_extra().get(h.id, {})
    # 병원이 대시보드에서 직접 입력한 응대·통역 언어가 있으면 그 값 (12/2). 없으면 가상 병원 자료의 예시값
    mine = (langs or {}).get(h.id)
    return {
        "hospital_id": h.id,
        "name_ko": h.name_ko,
        "name_en": h.name_en or h.name_ko,  # 영문 이름은 등록 병원 자료에만 있음
        "district": _district(h.sggu),
        "departments": [DEPT_KO.get(d, d) for d in h.departments],
        "is_registered_facility": h.is_registered_facility,
        "tel": h.tel or "",  # 목록에서 바로 전화번호 안내 (국내 거주자 안내 때 상세를 병원마다 다시 부르지 않게)
        # 응대 언어·AI 번역은 가상 병원 자료에만 있음. 실제 병원은 데이터가 없어 비움 (목록·추천이 같은 값을 보게, 2026-11-26)
        "staff_languages": mine[0] if mine else extra.get("staff_languages", []),
        "interpreter_languages": mine[1] if mine else [],
        "ai_translation_chat": extra.get("ai_translation_chat", False),
    }


def _hours(rows) -> dict[str, str | None]:
    """카드 규칙: 값 = 진료 시간, None = 휴진. 시간 정보가 없는 요일(unknown)은 휴진으로 보이지 않게 **빼 둔다**."""
    out: dict[str, str | None] = {}
    for x in rows:
        if x.state == "open":
            out[x.day] = f"{x.open_time:%H:%M}-{x.close_time:%H:%M}"
        elif x.state == "closed":
            out[x.day] = None
    return out


def _lunch(rows) -> dict[str, str]:
    """요일별 점심시간 "HH:MM-HH:MM" (진료하는 날 중 점심 정보가 있는 날만). 챗봇 초안이 서버 요청서 검사(_check_open)와
    같은 기준으로 점심시간도 막게 (11/26 — 13:30 같은 점심 시간은 초안이 만들어진 뒤 제출 때 422가 났음)."""
    return {x.day: f"{x.lunch_start:%H:%M}-{x.lunch_end:%H:%M}" for x in rows
            if x.state == "open" and x.lunch_start is not None and x.lunch_end is not None}


class HospitalGateway:
    def __init__(self, db: Session):
        self.db = db
        self._lang_map: dict[int, tuple[list[str], list[str]]] | None = None
        self._edited: dict[int, dict | None] = {}  # 병원 id → 병원이 고친 정보 (한 요청 안에서 한 번만 읽음)

    def _langs(self) -> dict[int, tuple[list[str], list[str]]]:
        """병원 id → (직접 응대, 통역 지원). 병원이 입력한 곳만. 한 요청 안에서 한 번만 읽음."""
        if self._lang_map is None:
            self._lang_map = {x.hospital_id: (_family(x.direct), _family(x.interpret)) for x in tenant_api.language_support(self.db)}
        return self._lang_map

    def _days(self, hospital_id: int, rows):
        """진료시간 줄: 병원이 '마이 병원'에서 고쳤으면 그 값 (12/3 — 예약 시간 검사 `_check_open`과 같은 기준), 아니면 공공데이터."""
        if hospital_id not in self._edited:
            self._edited[hospital_id] = tenant_service.hospital_info(self.db, hospital_id)
        info = self._edited[hospital_id]
        return list(tenant_service.days_from_info(info).values()) if info else rows

    def search(self, *, dept_code: str | None, district: str | None, registered_only: bool, open_on: str | None,
               limit: int, name: str | None = None) -> JSON:
        """`name`이 있으면 이름(한·영)에 그 말이 들어간 병원만 (12/2 — 이름으로 물으면 찾지 못했음). 진료과 없이 이름만도 됨."""
        rows = hospital_service.list_hospitals(
            self.db, dept=dept_code, sggu=f"대구{district}" if district else None,
            registered=True if registered_only else None, open_on=open_on,
        )
        if name:
            rows = [h for h in rows if name_matches(name, h.name_ko, h.name_en)]
        return {"count": len(rows), "hospitals": [_brief(h, self._langs()) for h in rows[:limit]]}

    def _detail(self, hospital_id: int):
        try:
            return hospital_service.get_detail(self.db, hospital_id)
        except AppError as e:
            if e.code == "not_found":
                return None
            raise

    def get(self, hospital_id: int, d=None) -> JSON | None:
        d = d or self._detail(hospital_id)
        if d is None:
            return None
        days = self._days(hospital_id, d.hours)
        info = self._edited[hospital_id] or {}  # 병원이 고친 주소·전화가 있으면 그 값 (주소를 고쳤으면 영문 주소는 옛 값이라 안 씀)
        moved = bool(info) and info["addr"] != (d.addr_ko or "")
        return {
            **_brief(d, self._langs()),
            "hours": _hours(days),
            "address_en": info["addr"] if moved else d.addr_en or d.addr_ko or "",
            "tel": info["tel"] if info else d.tel or "",
            "hours_source": f"{SOURCE_NOTE}, fetched {d.fetched_at:%Y-%m-%d}",
            # 챗봇으로 요청을 보낼 수 있는지 = 등록·영업 중 + 메디대구 입점 (결정 31: 지금은 가상 병원만).
            # d.can_request(등록·영업 중)만 보면 실제 병원도 true라 다음 턴에 "입점하지 않은 병원"으로 말이 바뀌었다 (2026-11-26)
            "can_request_consultation": bool(d.can_request) and hospital_id in self._accepting_demo_ids(),
        }

    # ---------- 조건 맞춤 제안·예약 = 가상 병원만 (결정 31) ----------

    def _accepting_demo_ids(self) -> list[int]:
        """`is_demo` + 등록 + 입점(요청 받기 켬)한 병원 id."""
        return list(self.db.scalars(
            select(Hospital.id).join(Tenant, Tenant.hospital_id == Hospital.id)
            .where(Hospital.is_demo.is_(True), Hospital.is_registered_facility.is_(True), Tenant.requests_enabled.is_(True))
            .order_by(Hospital.id)
        ))

    def booking_info(self, hospital_id: int) -> JSON | None:
        """예약 도구용 (가상 병원 데이터와 같은 모양). 없으면 None. `accepts_requests` = 메디대구로 요청을 받는 병원."""
        detail = self._detail(hospital_id)
        if detail is None:
            return None
        d = self.get(hospital_id, detail)
        extra = _demo_extra().get(hospital_id, {})
        return {
            "id": d["hospital_id"], "name_ko": d["name_ko"], "name_en": d["name_en"], "district": d["district"],
            "departments": d["departments"], "is_registered_facility": d["is_registered_facility"],
            "staff_languages": d["staff_languages"], "interpreter_languages": d["interpreter_languages"],
            "ai_translation_chat": extra.get("ai_translation_chat", False),
            "hours": d["hours"], "lunch": _lunch(self._days(hospital_id, detail.hours)), "address_en": d["address_en"], "tel": d["tel"],
            "accepts_requests": hospital_id in self._accepting_demo_ids(),
        }

    def demo_candidates(self, dept_code: str, district: str | None = None) -> list[JSON]:
        """조건 맞춤 제안 후보: 그 진료과가 있는 가상 입점 병원 (예약 도구용 모양)."""
        out = []
        for hid in self._accepting_demo_ids():
            h = self.booking_info(hid)
            if h and DEPT_KO.get(dept_code, dept_code) in h["departments"] and (not district or h["district"] == district):
                out.append(h)
        return out
