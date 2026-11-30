// 진료과별 관심 진료항목 코드 (11/30 B·C 묶음) — 서버 backend/src/modules/hospital/treatments.py와 같은 목록 (같이 고칠 것)
// 상담·예약 폼의 '관심 진료항목 (선택)' 칸, 관심 기록(interest), 요청서 treatment가 같은 코드. 이름은 i18n treatment.<code>
const SKIN = ['laser_toning', 'botox', 'filler', 'acne_scar', 'melasma'] as const;

export const TREATMENTS_BY_DEPT: Record<string, readonly string[]> = {
  dermatology: SKIN,
  plastic: SKIN,
  ophthalmology: ['lasik', 'smile_lasik', 'cataract', 'dry_eye'],
};

/** 진료과(들)의 진료항목 — 겹치면 한 번만. 목록이 없는 진료과뿐이면 [] (칸을 숨김) */
export function treatmentsFor(depts: readonly string[]): string[] {
  return [...new Set(depts.flatMap((d) => TREATMENTS_BY_DEPT[d] ?? []))];
}
