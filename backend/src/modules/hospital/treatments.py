"""진료과별 관심 진료항목 코드 (11/30 B·C 묶음 — docs/대시보드-BC-설계-2026-11-30.md 6절).

- 환자 상담·예약 폼의 '관심 진료항목 (선택)' 칸, 상세 '관심' 기록(page_events interest), 요청서 `treatment`가 같은 코드를 씀
- 글자는 화면 i18n (`treatment.<code>`). 화면 목록은 apps/web-platform/src/features/hospital/treatments.ts — 같이 고칠 것
- 목록이 없는 진료과(내과 등)는 칸을 숨기고 값을 받지 않음
"""

_SKIN = ("laser_toning", "botox", "filler", "acne_scar", "melasma")

TREATMENTS_BY_DEPT: dict[str, tuple[str, ...]] = {
    "dermatology": _SKIN,
    "plastic": _SKIN,
    "ophthalmology": ("lasik", "smile_lasik", "cataract", "dry_eye"),
}
ALL_TREATMENTS: frozenset[str] = frozenset(c for codes in TREATMENTS_BY_DEPT.values() for c in codes)
