// 병원이 대시보드 "마이 병원"에서 직접 고친 병원 정보 (환자 병원 목록·상세에 반영)
// 서버에 저장 (12/3, tenants.hospital_info): 병원은 PATCH /tenant/me { hospital_info }, 환자 화면은 로그인 없이 GET /tenant/public-profiles
// (전에는 이 브라우저 localStorage에만 있어 같은 브라우저에서만 보였음)
import type { Hospital } from './types';

/** 병원이 고칠 수 있는 칸 (공공데이터 원본 위에 덮어씀). null = 그 칸을 지움 */
export type HospitalEdit = {
  [K in 'addr' | 'tel' | 'url' | 'instagram' | 'hours' | 'lunchWeek' | 'lunchSat' | 'rcvWeek' | 'rcvSat' | 'sunday' | 'holiday'
    | 'parking' | 'parkingFee' | 'email' | 'parkingNote']?: Hospital[K] | null;
};

/** 서버가 주고받는 모양 (backend tenant/service.py HospitalInfo). 저장은 묶음 전체 */
export interface HospitalInfo {
  addr: string; tel: string; email: string; url: string; instagram: string;
  /** 월~일 7칸. null = 휴진 */
  hours: ([string, string] | null)[];
  lunch_week: string; lunch_sat: string; rcv_week: string; rcv_sat: string;
  holiday_closed: boolean;
  parking: number | null;
  parking_fee: boolean | null;
  parking_note: string;
}

export const editFromInfo = (i: HospitalInfo): HospitalEdit => ({
  addr: i.addr, tel: i.tel, email: i.email, url: i.url, instagram: i.instagram,
  hours: i.hours, lunchWeek: i.lunch_week, lunchSat: i.lunch_sat, rcvWeek: i.rcv_week, rcvSat: i.rcv_sat,
  sunday: i.hours[6] ? '' : 'closed', holiday: i.holiday_closed ? 'closed' : '',
  parking: i.parking, parkingFee: i.parking_fee, parkingNote: i.parking_note,
});

// 병원 id(ykiho) → 고친 값. 병원 목록을 받을 때 같이 받아 둠 (languageSupport.ts loadPublicProfiles)
let fromServer: Record<string, HospitalEdit> = {};

export function setOverrides(all: Record<string, HospitalEdit>) {
  fromServer = all;
}

export const readOverrides = () => fromServer;

/** 원본 + 병원 수정값 (빈 칸·null로 저장한 건 지운 것으로 봄) */
export function applyOverride(h: Hospital, all: Record<string, HospitalEdit> = fromServer): Hospital {
  const e = all[h.id];
  if (!e) return h;
  const out: Hospital = { ...h, edited: true };
  for (const [k, v] of Object.entries(e)) {
    const key = k as keyof Hospital;
    if (v === '' || v == null) delete (out as unknown as Record<string, unknown>)[key];
    else (out as unknown as Record<string, unknown>)[key] = v;
  }
  return out;
}
