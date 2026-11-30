// 대시보드 A 묶음 집계 API (11/30, docs/대시보드-A-집계-설계-2026-11-30.md 5절) — 예시값(sample.ts) 카드를 실제 값으로
// GET /tenant/analytics/{inflow,booking,aftercare,revenue,share}. 값은 코드(lang·reason·day·treatment), 글자는 bookingShared 라벨
// null = 소표본이라 서버가 숨김 (언어 칸 "5 미만", 평균·비율 "집계 전")
import { useEffect, useState } from 'react';
import { isStaffPreview, readStaffToken } from '../../../features/staff/staffSession';
import { staffGet } from './staffGet';
import { todayKst } from './bookingShared';
import { useStaffExpired } from './useStaffExpired';

type Period = { from: string; to: string; prevFrom: string; prevTo: string };

export type InflowRes = {
  period: Period;
  languages: { lang: string; consults: number | null; bookings: number | null }[];
  treatments: { treatment: string; consults: number; views: number | null }[];
  buttons: { target: string; n: number }[] | null; // 상세 버튼 (11/30 B·C, 방문 30회 미만이면 null)
  preVisitTopics: { topic: string; n: number }[]; // 방문 전 질문 주제 (키워드 규칙)
  suppressed: string[];
};

export type BookingRes = {
  period: Period;
  firstReply: { medianMin: number | null; prevMedianMin: number | null; within1h: number | null; outsideHours: number | null; n: number };
  cancelReasons: { reason: string; n: number }[];
  rejectReasons: { reason: string; n: number }[];
  repeatChanges: number;
  preferredDays: { day: string; req: number; ok: number }[];
  suppressed: string[];
};

export type AftercareRes = {
  period: Period;
  keywords: { tag: string; now: number; prev: number }[];
  firstReply: { avgMin: number | null; n: number };
  // 만족도 (11/30 B·C): 3건 미만이면 avg null·칩 [] — good = 4~5점의 칩, bad = 1~3점의 칩
  satisfaction?: { avg: number | null; n: number; good: { tag: string; n: number }[]; bad: { tag: string; n: number }[] };
  suppressed: string[];
};

export type RevenueRes = { months: { month: string; revenue: number; count: number }[] };

export type ShareRes = {
  period: Period;
  dept: string | null;
  views: number | null;
  requests: number | null;
  deptViews: number | null;
  suppressed: string[];
};

// 로그인 없는 미리보기(개발 서버 ?preview=1): 카드는 예시값(sample.ts) + "예시" 배지 그대로
export const previewMode = () => !readStaffToken() && isStaffPreview();

// 분 → "2시간 40분" (1시간 미만은 "40분")
export const hm = (min: number) => (min >= 60 ? `${Math.floor(min / 60)}시간 ${min % 60}분` : `${min}분`);

// 이번 달 1일 ~ 오늘 (한국 날짜) 쿼리
export const monthRange = () => {
  const to = todayKst();
  return `from=${to.slice(0, 8)}01&to=${to}`;
};

// path가 null이면 부르지 않음. 토큰이 없으면(미리보기 포함) 부르지 않음 → 카드가 예시값을 씀 (previewMode와 같은 규칙: 토큰이 있으면 실제 값)
// 401이면 로그인 화면으로(다른 카드와 같음), 그 밖의 실패(404 포함 — 새 API가 없는 서버)는 failed
export function useAnalytics<T>(path: string | null): { data: T | null; failed: boolean } {
  const onExpired = useStaffExpired();
  const [state, setState] = useState<{ data: T | null; failed: boolean }>({ data: null, failed: false });
  useEffect(() => {
    if (!path || !readStaffToken()) return; // 미리보기 표시가 남은 탭에서 로그인해도 부름 (11/30 검토 — 전에는 '불러오는 중…'에서 멈춤)
    let alive = true;
    staffGet(path, { first: false })
      .then((r) => {
        if (!alive) return;
        if (r.status === 401) { onExpired(); return; }
        setState(r.ok ? { data: r.body as T, failed: false } : { data: null, failed: true });
      })
      .catch(() => { if (alive) setState({ data: null, failed: true }); });
    return () => { alive = false; };
  }, [path, onExpired]);
  return state;
}
