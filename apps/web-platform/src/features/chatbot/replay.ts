// 화면 따라가기 (12/1 제안서 A안 · docs/챗봇-옆패널-화면따라가기-제안서-2026-12-01.md)
// AI가 마우스를 움직이는 게 아니라, 서버가 돌려준 카드(요청서 초안 booking_draft · 예약 폼 booking_form)를 화면 이벤트로 바꿔 차례로 재생한다.
// - 이벤트 모양은 참고 사례와 같게: navigate(이동할 주소) · patch(화면, 칸, 값). 지금은 카드에서 프론트가 만들고,
//   나중에 서버가 같은 모양을 챗봇 답(ui_events)으로 보내면 eventsFrom만 바꾸면 됨
// - 화면이 아직 뜨는 중이면 patch는 기다렸다가, 화면이 준비되면(markReady) 넘김. 화면은 index까지의 patch를 모두 적용(늦게 떠도 같은 결과)
// - human in the loop (12/1): AI는 사용자가 말한 값만 채우고 멈춤 → 빈칸(missing)·동의·보내기는 환자가 예약 화면에서 직접.
//   AI는 제출하지 않음 (결정 3·32)
import { useSyncExternalStore } from 'react';
import { withFade } from '../../components/fade';
import type { ChatCard } from './chatApi';

export type DraftData = Extract<ChatCard, { type: 'booking_draft' }>['data'];
export type FormData = Extract<ChatCard, { type: 'booking_form' }>['data'];
export type ReplayCard = Extract<ChatCard, { type: 'booking_draft' | 'booking_form' }>;
export type Target = 'date' | 'time' | 'dept' | 'language' | 'nationality' | 'visa' | 'note';
export type Step = 'hospital' | Target | 'you';
export type UiEvent =
  | { type: 'navigate'; to: string; step: Step }
  | { type: 'patch'; screen: string; target: Target; value: string; step: Step }
  | { type: 'wait'; step: 'you' };

export type Replay = {
  key: string; // 어떤 카드의 재생인지
  hospital: string; // 웹 병원 id (DEMO-9001)
  events: UiEvent[];
  index: number; // 지금 재생 중인 이벤트 (-1 = 시작 전)
  status: 'playing' | 'waiting' | 'sent'; // waiting = 환자가 빈칸·동의·보내기를 할 차례
  slots: string[]; // 희망 일시 전부 (화면에는 첫 번째)
  missing: Target[]; // 환자가 직접 채울 칸 (예약 폼 카드)
  picked: Target[]; // 환자가 채팅 안 선택지에서 직접 고른 칸 — 예약 화면에서 'AI' 표시를 붙이지 않음 (12/2)
};

// 챗봇 병원 id(숫자) → 웹 병원 id. 시연 병원은 DEMO-9001 모양 (ChatCards 병원 링크와 같은 규칙)
export function webHospitalId(items: { id: string | number }[] | undefined, dbId: number): string | null {
  const x = items?.find((h) => h.id === `DEMO-${dbId}` || String(h.id) === String(dbId));
  return x ? String(x.id) : null;
}

// 카드 → 화면에 채울 값 (사용자가 말한 값만). 초안은 draft, 예약 폼은 known
type Values = { slots: string[]; dept?: string; language?: string; nationality?: string; visa?: string; note?: string };
function valuesOf(card: ReplayCard): Values {
  if (card.type === 'booking_form') {
    const k = card.data.known;
    // visa: 서버는 넣지 않음 (모델이 지어 넣던 칸) — 채팅 안 선택지에서 환자가 직접 고른 경우만 (BookingChoices, 12/2)
    const visa = k.visa_needed === true ? 'yes' : k.visa_needed === false ? 'no' : undefined;
    return { slots: k.preferred_slots ?? [], dept: k.department_code, language: k.language, nationality: k.nationality, visa, note: k.inquiry };
  }
  const d = card.data.draft as Record<string, unknown>;
  const visa = d.visa_needed === true ? 'yes' : d.visa_needed === false ? 'no' : undefined;
  return { slots: (d.preferred_slots as string[] | undefined) ?? [], dept: d.department_code as string | undefined,
    language: d.language as string | undefined, nationality: d.nationality as string | undefined, visa, note: d.inquiry as string | undefined };
}
// 서버 빈칸 이름 → 화면 칸
const MISSING: Record<string, Target[]> = {
  preferred_slots: ['date', 'time'], department: ['dept'], language: ['language'], nationality: ['nationality'],
  visa_needed: ['visa'], inquiry: ['note'],
};

export const replayKey = (card: ReplayCard) =>
  `${card.type}|${card.data.hospital_id}|${valuesOf(card).slots.join(',')}|${card.type === 'booking_form' ? card.data.missing.join(',') : ''}`;

// 카드 → 화면 이벤트. 희망 일시는 'YYYY-MM-DD HH:MM'(한국 시간) 1~3개 → 화면에는 첫 번째
export function eventsFrom(card: ReplayCard, webId: string): UiEvent[] {
  const v = valuesOf(card);
  const slot = v.slots[0] ?? '';
  const screen = `reserve:${webId}`;
  const ev: UiEvent[] = [{ type: 'navigate', to: `/hospitals/${encodeURIComponent(webId)}`, step: 'hospital' },
    { type: 'navigate', to: `/reserve/${encodeURIComponent(webId)}`, step: 'date' }];
  const patch = (target: Target, value: string | undefined) => {
    if (value) ev.push({ type: 'patch', screen, target, value, step: target });
  };
  patch('date', /^\d{4}-\d{2}-\d{2}/.test(slot) ? slot.slice(0, 10) : undefined);
  patch('time', /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/.test(slot) ? slot.slice(11, 16) : undefined);
  patch('dept', v.dept);
  patch('language', v.language);
  patch('nationality', v.nationality);
  patch('visa', v.visa);
  patch('note', v.note);
  ev.push({ type: 'wait', step: 'you' });
  return ev;
}

// ---- 상태 (화면 밖 하나) ----
let state: Replay | null = null;
const listeners = new Set<() => void>();
const set = (s: Replay | null) => {
  state = s;
  listeners.forEach((l) => l());
};
const subscribe = (l: () => void) => {
  listeners.add(l);
  return () => void listeners.delete(l);
};
export const useReplay = () => useSyncExternalStore(subscribe, () => state);

// 화면 준비 신호 (예약 화면이 병원 정보를 받은 뒤 markReady('reserve:DEMO-9001'))
const ready = new Set<string>();
export const markReady = (screen: string) => void ready.add(screen);
export const unmarkReady = (screen: string) => void ready.delete(screen);

// 주소 이동은 라우터가 있는 곳(ChatDock)이 등록
let go: ((to: string) => void) | null = null;
export const setReplayNavigator = (fn: ((to: string) => void) | null) => {
  go = fn;
};

const reduced = () => typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
const sleep = (ms: number) => new Promise((r) => setTimeout(r, reduced() ? Math.min(ms, 120) : ms));
const PACE = { navigate: 1100, patch: 750 }; // 화면 이동 뒤 · 칸 하나 채운 뒤 기다리는 시간

let run = 0; // 새 재생이 시작되면 이전 재생은 멈춤
export async function startReplay(card: ReplayCard, webId: string, picked: Target[] = []) {
  const my = ++run;
  const events = eventsFrom(card, webId);
  const v = valuesOf(card);
  const missing = card.type === 'booking_form' ? [...new Set(card.data.missing.flatMap((m) => MISSING[m] ?? []))] : [];
  set({ key: replayKey(card), hospital: webId, events, index: -1, status: 'playing', slots: v.slots, missing, picked });
  for (let i = 0; i < events.length; i++) {
    if (my !== run) return;
    const e = events[i];
    if (e.type === 'navigate') {
      go?.(e.to);
      set({ ...state!, index: i });
      await sleep(PACE.navigate);
    } else if (e.type === 'patch') {
      for (let w = 0; w < 60 && !ready.has(e.screen); w++) await sleep(100); // 화면이 뜰 때까지 (최대 6초) 보관
      if (my !== run) return;
      set({ ...state!, index: i });
      await sleep(PACE.patch);
    } else {
      set({ ...state!, index: i, status: 'waiting' });
    }
  }
}

// 예약 화면에서 보내기 성공 → 재생 끝 (완료 화면은 예약 화면이 그대로 보여 줌)
export function replaySent() {
  if (state) withFade(() => set({ ...state!, status: 'sent' })); // 안내 상자가 사라지는 것도 부드럽게
}
// 직접 고르기·닫기
export function stopReplay() {
  run++;
  if (state) withFade(() => set(null));
}

// 화면이 적용할 값: index까지의 patch (늦게 뜬 화면도 같은 결과)
export function appliedPatches(r: Replay | null, screen: string): Partial<Record<Target, string>> {
  const out: Partial<Record<Target, string>> = {};
  if (!r) return out;
  r.events.slice(0, r.index + 1).forEach((e) => {
    if (e.type === 'patch' && e.screen === screen) out[e.target] = e.value;
  });
  return out;
}
export const currentStep = (r: Replay | null): Step | null => (r && r.index >= 0 ? r.events[r.index].step : null);
// 단계 표시용: 이 재생에 나오는 단계 (중복 없이 순서대로)
export const stepsOf = (r: Replay): Step[] => [...new Set(r.events.map((e) => e.step))];
