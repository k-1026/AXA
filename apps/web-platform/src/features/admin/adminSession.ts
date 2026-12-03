import { readSessionSetting, writeSessionSetting } from '../../components/storage';

// 관리자 토큰 (관리자 페이지 /admin, 11/30). 환자·직원 토큰과 따로, 이 탭(sessionStorage)에만 — 탭을 닫으면 사라짐
// 로그인 화면에 관리자 버튼은 없음: 환자 로그인 칸에 .env의 관리자 계정을 넣으면 백엔드가 관리자 토큰을 줌
// 화면 진입만 막는 용도. 실제 권한(관리자 API)은 백엔드가 토큰으로 확인한다
const KEY = 'adminToken';

export const readAdminToken = () => readSessionSetting(KEY);
export const saveAdminToken = (token: string) => writeSessionSetting(KEY, token);
export const clearAdminToken = () => writeSessionSetting(KEY, null);

/** JWT 가운데 부분의 role (서명 확인은 백엔드). 관리자 토큰인지 화면 이동만 고르는 데 씀 */
export function tokenRole(token: string): string | null {
  try {
    const part = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    return JSON.parse(atob(part)).role ?? null;
  } catch {
    return null;
  }
}
