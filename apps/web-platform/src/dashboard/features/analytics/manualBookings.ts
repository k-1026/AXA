// 수기 예약 (전화·방문 접수처럼 병원이 직접 넣는 예약) 저장소
// 11/30 B·C 묶음: 서버 저장 (GET·POST·PATCH·DELETE /tenant/manual-bookings, 병원별) → 다른 직원·기기에서도 보임
// 로그인 없는 미리보기(토큰 없음)만 전처럼 이 브라우저(localStorage)에 — 화면 코드는 그대로
import { readStaffToken } from '../../../features/staff/staffSession';
import { call } from './bookingShared';

const API = '/tenant/manual-bookings';
const fields = (b: Omit<ManualBooking, 'id'>) => ({ slot: b.slot, name: b.name, treatment: b.treatment, memo: b.memo, status: b.status });
export type ManualStatus = 'confirmed' | 'visited' | 'no_show' | 'cancelled';
export type ManualBooking = {
  id: string;
  slot: string; // ISO (UTC)
  name: string; // 환자 표시 이름 또는 메모용 호칭 (실명 대신 이니셜 권장)
  treatment: string;
  memo: string;
  status: ManualStatus;
};

const KEY = 'md.dashboard.manualBookings';

function read(): ManualBooking[] {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as ManualBooking[]) : [];
  } catch {
    return [];
  }
}

function write(list: ManualBooking[]) {
  try { localStorage.setItem(KEY, JSON.stringify(list)); } catch { /* 저장 못 하는 환경(사생활 보호 창 등): 이번 화면에서만 유지 */ }
}

export async function listManual(): Promise<ManualBooking[]> {
  if (readStaffToken()) return call<ManualBooking[]>(API);
  return read();
}

export async function saveManual(b: Omit<ManualBooking, 'id'> & { id?: string }): Promise<ManualBooking> {
  if (readStaffToken()) {
    const body = JSON.stringify(fields(b));
    return b.id ? call<ManualBooking>(`${API}/${b.id}`, { method: 'PATCH', body }) : call<ManualBooking>(API, { method: 'POST', body });
  }
  const list = read();
  const item: ManualBooking = { ...b, id: b.id ?? `M-${Date.now().toString(36).toUpperCase()}` };
  const i = list.findIndex((x) => x.id === item.id);
  if (i >= 0) list[i] = item; else list.push(item);
  write(list);
  return item;
}

export async function removeManual(id: string): Promise<void> {
  if (readStaffToken()) {
    await call(`${API}/${id}`, { method: 'DELETE' });
    return;
  }
  write(read().filter((x) => x.id !== id));
}
