// 예약 요청 API (docs/backend-contracts.md 6·6-1절). 흐름: 환자 예약 요청(대기) → 병원 확정 → 내 예약에 "확정"
// 화면의 병원 id는 심평원 요양기관 기호(ykiho), 백엔드 경로는 숫자 병원 id → 등록 병원 목록으로 바꿔서 부른다
import { api } from '../../components/api';
import { isVisitDone, type BookingRequest, type BookingStatus, type RejectReason } from './types';
import type { DepartmentKey } from '../hospital/types';

export const KST_OFFSET = '+09:00';
// 동의 문구 버전. privacy = 개인정보 처리방침 개정일, overseas_transfer = 번역(해외 AI) 안내 문구 날짜
export const OVERSEAS_VERSION = '2026-11-18';

interface ServerBooking {
  id: string;
  hospital_id: number;
  replies?: { text_ko: string; text_translated: string | null; sent_at: string }[]; // 병원이 보낸 답장만 (contracts 6-1)
  questions?: { text_original: string; created_at: string }[]; // 방문 전 내가 보낸 질문 (결정 32)
  status: BookingStatus;
  lang: string;
  preferred_slots: string[];
  department_code: string;
  treatment?: string | null; // 관심 진료항목 코드 (11/30)
  message_original: string | null;
  confirmed_slot: string | null;
  created_at: string;
  reject_reason?: RejectReason | null; // 거절 사유 코드 (contracts 6-1)
  satisfaction_done?: boolean; // 방문 뒤 만족도를 냈는지만 (점수는 안 옴, 11/30)
}

interface HospitalRef {
  id: number;
  ykiho: string;
}

export interface BookingExtra {
  nationality: string; // ISO 2자리
  consents: { kind: 'privacy' | 'overseas_transfer'; version: string }[];
  treatment?: string; // 관심 진료항목 코드 (선택, 11/30 B·C 묶음 — features/hospital/treatments.ts)
  visaNeeded?: boolean; // 병원의 비자 서류 도움 (예약 화면에서 환자가 고름, 12/1). 없으면 false
}

// 등록 병원 ykiho ↔ 백엔드 id (한 번만 불러 둠)
let refs: Promise<HospitalRef[]> | null = null;
const hospitalRefs = () => {
  refs ??= api<HospitalRef[]>('/hospitals?registered=true').catch((e) => {
    refs = null;
    throw e;
  });
  return refs;
};
export const serverIdOf = async (ykiho: string) => (await hospitalRefs()).find((h) => h.ykiho === ykiho)?.id;
export const ykihoOf = async (id: number) => (await hospitalRefs()).find((h) => h.id === id)?.ykiho;

// UTC ISO → 한국 날짜·시간
function kstParts(iso: string): { date: string; time: string } {
  const d = new Date(Date.parse(iso) + 9 * 3600_000).toISOString();
  return { date: d.slice(0, 10), time: d.slice(11, 16) };
}

export function toLocal(s: ServerBooking): BookingRequest {
  const when = kstParts(s.confirmed_slot ?? s.preferred_slots[0]);
  return {
    ...when,
    language: s.lang,
    note: s.message_original ?? undefined,
    status: s.status, // 방문 완료·미방문도 서버 상태 그대로 (결정 19)
    serverId: s.id,
    rejectReason: s.reject_reason ?? undefined,
    satisfactionDone: s.satisfaction_done ?? false,
    dept: s.department_code as DepartmentKey,
    treatmentCode: s.treatment ?? undefined,
    bookingNo: s.status === 'confirmed' || isVisitDone(s.status) ? s.id.slice(0, 8).toUpperCase() : undefined, // 결제 확인(paid)도 예약번호 유지 (11/30 검증)
  };
}

export async function createBooking(
  token: string,
  ykiho: string,
  dept: string,
  b: Omit<BookingRequest, 'status'>,
  extra: BookingExtra,
): Promise<{ server: ServerBooking; local: BookingRequest }> {
  const id = await serverIdOf(ykiho);
  if (id === undefined) throw new Error('hospital.not_requestable');
  let timezone = 'Asia/Seoul';
  try {
    timezone = Intl.DateTimeFormat().resolvedOptions().timeZone || timezone;
  } catch {
    /* 기본값 */
  }
  const server = await api<ServerBooking>(`/hospitals/${id}/booking-requests`, {
    method: 'POST',
    token,
    body: {
      department_code: dept,
      preferred_slots: [`${b.date}T${b.time}:00${KST_OFFSET}`],
      patient_timezone: timezone,
      lang: b.language,
      nationality: extra.nationality,
      contact_method: 'email',
      visa_needed: extra.visaNeeded ?? false,
      message: b.note || undefined,
      treatment: extra.treatment || undefined,
      residency: 'short_term',
      consents: extra.consents,
    },
  });
  return { server, local: toLocal(server) };
}

export const listMine = (token: string) => api<ServerBooking[]>('/me/booking-requests', { token });

// 방문 뒤 만족도 (11/30): 별점 1~5 + 칩(선택). 1번만 — 두 번째는 409 satisfaction.exists
export const rateVisit = (token: string, id: string, score: number, tags: string[]) =>
  api<ServerBooking>(`/me/booking-requests/${id}/satisfaction`, { method: 'POST', token, body: { score, tags } });

// 상담 화면에서 보낸 글 = 그 병원 예약 요청에 붙는 방문 전 질문 (결정 32) → 병원 대시보드 상담 채팅에 바로 보임
export const askQuestion = (token: string, serverId: string, text: string) =>
  api<ServerBooking>(`/me/booking-requests/${serverId}/questions`, { method: 'POST', token, body: { text } });

export const cancelMine = (token: string, serverId: string) =>
  api<ServerBooking>(`/me/booking-requests/${serverId}/cancel`, { method: 'POST', token, body: {} });

// 병원이 제안한 시간(proposed)을 환자가 수락 → confirmed (백엔드 patient_accept, AGENTS.md 6절의 유일한 예외)
export const acceptMine = (token: string, serverId: string) =>
  api<ServerBooking>(`/me/booking-requests/${serverId}/accept`, { method: 'POST', token, body: {} });

export type { ServerBooking };
