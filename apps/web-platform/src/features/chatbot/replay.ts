// 화면 따라가기 (12/1 제안서 A안 · docs/챗봇-옆패널-화면따라가기-제안서-2026-12-01.md)
// AI가 마우스를 움직이는 게 아니라, 서버가 돌려준 요청서 초안(booking_draft)을 화면 이벤트로 바꿔 차례로 재생한다.
// - 이벤트 모양은 참고 사례와 같게: navigate(이동할 주소) · patch(화면, 칸, 값). 지금은 초안에서 프론트가 만들고,
//   나중에 서버가 같은 모양을 챗봇 답(ui_events)으로 보내면 eventsFromDraft만 바꾸면 됨
// - 화면이 아직 뜨는 중이면 patch는 기다렸다가, 화면이 준비되면(markReady) 넘김. 화면은 index까지의 patch를 모두 적용(늦게 떠도 같은 결과)
// - 동의 체크·보내기는 하지 않음: 마지막 단계는 "동의는 직접" 표시에서 멈춤 (AI는 제출하지 않음, 결정 3·32)
import { useSyncExternalStore } from 'react';
import type { ChatCard } from './chatApi';

export type DraftData = Extract<ChatCard, { type: 'booking_draft' }>['data'];
export type Target = 'date' | 'time' | 'dept' | 'language' | 'nationality';
export type Step = 'hospital' | Target | 'consent';
export type UiEvent =
  | { type: 'navigate'; to: string; step: Step }
  | { type: 'patch'; screen: string; target: Target; value: string; step: Step }
  | { type: 'wait'; step: 'consent' };

export type Replay = {
  key: string; // 어떤 초안의 재생인지 (메시지 id)
  hospital: string; // 웹 병원 id (DEMO-9001)
  events: UiEvent[];
  index: number; // 지금 재생 중인 이벤트 (-1 = 시작 전)
  status: 'playing' | 'waiting' | 'sent'; // waiting = 동의·보내기를 기다림
  slots: string[]; // 초안의 희망 일시 전부 (화면에는 첫 번째)
};

// 챗봇 병원 id(숫자) → 웹 병원 id. 시연 병원은 DEMO-9001 모양 (ChatCards 병원 링크와 같은 규칙)
export function webHospitalId(items: { id: string | number }[] | undefined, dbId: number): string | null {
  const x = items?.find((h) => h.id === `DEMO-${dbId}` || String(h.id) === String(dbId));
  return x ? String(x.id) : null;
}

// 같은 초안인지 (카드마다 한 번만 자동 재생, 버튼 상태)
export const replayKey = (data: DraftData) =>
  `${data.hospital_id}|${(((data.draft as Record<string, unknown>).preferred_slots as string[] | undefined) ?? []).join(',')}`;

// 초안 → 화면 이벤트. 희망 일시는 'YYYY-MM-DD HH:MM'(한국 시간) 1~3개 → 화면에는 첫 번째
export function eventsFromDraft(data: DraftData, webId: string): UiEvent[] {
  const d = data.draft as Record<string, unknown>;
  const slot = ((d.preferred_slots as string[] | undefined) ?? [])[0] ?? '';
  const screen = `reserve:${webId}`;
  const ev: UiEvent[] = [{ type: 'navigate', to: `/hospitals/${encodeURIComponent(webId)}`, step: 'hospital' },
    { type: 'navigate', to: `/reserve/${encodeURIComponent(webId)}`, step: 'date' }];
  const patch = (target: Target, value: unknown) => {
    if (typeof value === 'string' && value) ev.push({ type: 'patch', screen, target, value, step: target });
  };
  patch('date', slot.slice(0, 10));
  patch('time', slot.slice(11, 16));
  patch('dept', d.department_code);
  patch('language', d.language);
  patch('nationality', d.nationality);
  ev.push({ type: 'wait', step: 'consent' });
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
export const replayNow = () => state;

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
export async function startReplay(key: string, data: DraftData, webId: string) {
  const my = ++run;
  const events = eventsFromDraft(data, webId);
  const slots = (((data.draft as Record<string, unknown>).preferred_slots as string[] | undefined) ?? []);
  set({ key, hospital: webId, events, index: -1, status: 'playing', slots });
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

// 요청서 카드에서 보내기 성공 → 예약 화면은 완료 화면으로
export function replaySent(hospitalDbId: number) {
  if (state && (state.hospital === `DEMO-${hospitalDbId}` || state.hospital === String(hospitalDbId))) set({ ...state, status: 'sent' });
}
// 직접 고르기·닫기
export function stopReplay() {
  run++;
  set(null);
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
