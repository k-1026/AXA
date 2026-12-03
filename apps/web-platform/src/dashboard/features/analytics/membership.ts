// 병원 회원 등급 (요금안 v4: 기본 회원 무료 + 수수료 13% / 프리미엄 연 ₩1,800,000 + 수수료 8%, 금액은 가정값)
// "진료·결제 확인" · "마이 병원" · 지난달 한마디가 같은 값을 씀
// - 로그인한 병원: **서버 등급**(GET /tenant/me plan — 관리자 페이지 정산과 같은 값). 등급 변경은 관리자 페이지에서만
//   (12/2 점검: 전에는 이 브라우저 저장값(없으면 프리미엄)을 써서, 서버가 기본 13%인 병원도 대시보드는 8%로 계산했음)
// - 로그인 없는 미리보기: 이 브라우저(localStorage) 값 — "마이 병원"에서 바꿔 볼 수 있음
import { useEffect, useState } from 'react';
import { readStaffToken } from '../../../features/staff/staffSession';
import { previewMode } from './analyticsApi';
import { loadHospitalProfile } from './hospitalProfile';

export type Tier = 'basic' | 'premium';
export const TIERS: Record<Tier, { name: string; rate: number; yearFee: number; desc: string }> = {
  basic: { name: '기본 회원', rate: 0.13, yearFee: 0, desc: '회원비 없음 · 방문 완료·결제 확인된 진료비의 13%' },
  premium: { name: '프리미엄 회원', rate: 0.08, yearFee: 1800000, desc: '연 ₩1,800,000 (월 ₩150,000) · 방문 완료·결제 확인된 진료비의 8%' },
};

const KEY = 'md.dashboard.membership';
const EVENT = 'md-membership';

function read(): Tier {
  try { return localStorage.getItem(KEY) === 'basic' ? 'basic' : 'premium'; } catch { return 'premium'; }
}

export function saveTier(t: Tier) {
  try { localStorage.setItem(KEY, t); } catch { /* 무시 */ }
  window.dispatchEvent(new Event(EVENT)); // 같은 화면의 다른 탭 컴포넌트도 바로 반영
}

// 등급을 서버에서 읽는 화면인지 (로그인한 병원). 이때는 화면에서 등급을 바꾸지 못함
export const tierFromServer = () => !previewMode();

let server: { token: string; tier: Tier } | null = null; // 마지막으로 받은 서버 등급 (탭을 옮겨도 깜빡이지 않게)

// loaded = 등급을 확정했는지 (서버 값을 받기 전에는 false — 수수료를 틀린 요율로 잠깐 보여 주지 않게)
export function useTierState(): { tier: Tier; loaded: boolean } {
  const live = tierFromServer();
  const token = live ? readStaffToken() : null;
  const known = live && server && server.token === token ? server.tier : null;
  const [tier, setTier] = useState<Tier>(() => known ?? (live ? 'basic' : read()));
  const [loaded, setLoaded] = useState(!live || known !== null);
  useEffect(() => {
    if (live) {
      let alive = true;
      loadHospitalProfile(token).then((p) => {
        if (!alive || !p) return;
        if (token) server = { token, tier: p.plan };
        setTier(p.plan);
        setLoaded(true);
      });
      return () => { alive = false; };
    }
    const on = () => setTier(read());
    window.addEventListener(EVENT, on);
    window.addEventListener('storage', on);
    return () => { window.removeEventListener(EVENT, on); window.removeEventListener('storage', on); };
  }, [live, token]);
  return { tier, loaded };
}

export function useTier(): Tier {
  return useTierState().tier;
}
