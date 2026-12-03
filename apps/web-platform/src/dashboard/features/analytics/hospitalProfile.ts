// 로그인한 병원 정보: GET /tenant/me(이름·hospital_id·병원이 고친 병원 정보) + /data/hospitals.json(공공데이터 기본값: 구·진료시간·점심·가상 여부)
// 헤더 병원 이름·진료과, 대기 시간(진료시간 기준) 계산이 같이 씀. 토큰별로 한 번만 불러와 재사용 (다른 계정으로 로그인하면 토큰이 바뀌어 새로 불러옴)
import { call } from './bookingShared';
import { applyOverride, editFromInfo, type HospitalInfo } from '../../../features/hospital/overrides';
import type { Hospital } from '../../../features/hospital/types';

export type HospitalProfile = {
  hospital: Hospital | null; // 병원 목록의 이 병원 (병원이 고친 값 반영) — 마이 병원 화면이 씀
  name: string;
  district: string | null;
  demo: boolean;
  depts: string[]; // 진료과 코드 (dermatology·plastic·ophthalmology …)
  hours: ([string, string] | null)[] | null; // 월~일
  lunch: [string, string] | null;
  status: string; // 입점 승인 상태 (관리자 페이지, 11/30): pending · approved · rejected · suspended
  rejectReason: string | null;
  plan: 'basic' | 'premium'; // 회원 등급 (서버 값 — 관리자 정산과 같은 값, 12/2)
  // 응대·통역 언어 (서버 값, 12/2). null = 아직 입력 안 함
  directLanguages: string[] | null;
  interpretLanguages: string[] | null;
};

let cached: { token: string; p: Promise<HospitalProfile | null> } | null = null;

export function loadHospitalProfile(token: string | null): Promise<HospitalProfile | null> {
  if (!token) return Promise.resolve(null);
  if (cached?.token === token) return cached.p;
  const p = (async (): Promise<HospitalProfile | null> => {
    try {
      const me = await call<{ hospital_id: number; display_name: string; status?: string; reject_reason?: string | null; plan?: string;
        direct_languages?: string[] | null; interpret_languages?: string[] | null; hospital_info?: HospitalInfo | null }>('/tenant/me');
      const d = await fetch('/data/hospitals.json').then((r) => r.json()).catch(() => ({}));
      const raw = (d.items ?? []).find((x: { id: string | number }) => x.id === `DEMO-${me.hospital_id}` || String(x.id) === String(me.hospital_id));
      // 마이 병원에서 고친 주소·진료시간 등 반영 (서버 값, 12/3 — 전에는 이 브라우저 저장값)
      const h: Hospital | undefined = raw ? applyOverride(raw, me.hospital_info ? { [raw.id]: editFromInfo(me.hospital_info) } : {}) : undefined;
      const m = /(\d{2}:\d{2})~(\d{2}:\d{2})/.exec(h?.lunchWeek || '');
      return {
        hospital: h ?? null,
        name: me.display_name || h?.name || '우리 병원',
        district: h?.district ?? null,
        demo: !!h?.demo,
        depts: Array.isArray(h?.depts) ? h.depts : [],
        hours: Array.isArray(h?.hours) ? h.hours : null,
        lunch: m ? [m[1], m[2]] as [string, string] : null,
        status: me.status ?? 'approved',
        rejectReason: me.reject_reason ?? null,
        plan: me.plan === 'premium' ? 'premium' : 'basic',
        directLanguages: me.direct_languages ?? null,
        interpretLanguages: me.interpret_languages ?? null,
      };
    } catch {
      cached = null; // 실패하면 다음에 다시 시도
      return null;
    }
  })();
  cached = { token, p };
  return p;
}

// 마이 병원에서 저장한 뒤: 다음에 부를 때 새로 읽게 (헤더·대기 시간 계산도 새 진료시간으로)
export function refreshHospitalProfile() {
  cached = null;
}
