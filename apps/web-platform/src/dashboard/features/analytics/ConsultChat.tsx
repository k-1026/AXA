// 상담·예약 "상담 채팅" (운영 후 모드). 옛 /dashboard/legacy 상담 채팅을 새 디자인으로
// 왼쪽: 처리 중인 요청(대기·시간 제안함·확정) · 오른쪽: 요청서·답장·방문 전 질문을 시간순 + 처리 버튼 + 답장 보내기
// 답장: POST /tenant/booking-requests/{id}/replies — 환자에게 가는 글은 확인 단계를 한 번 더 거침 (직원 승인 = 발송, compliance)
// AI 초안 (12/1): POST .../reply-draft → 답장 칸에만 넣음(저장 X). 직원이 고쳐 보내면 ai_draft: true로 기록 (번역 동의 있는 요청만)
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { readStaffToken } from '../../../features/staff/staffSession';
import {
  ACTIONS, ActionDialog, Expired, ST, call, errText, loadOpenRequests, reqId, reqTitle, reqWho, slotLabel,
  type ActionMode, type DbReq, TR_KO_CONSULT, TR_RETRYING, isKoConsult, retryTranslations } from './bookingShared';
import { WaitBadge, WaitLegend, clinicMinutes, useClinicClock, waitLevel } from './waitTime';

type Msg = { from: 'patient' | 'staff'; main: string; sub: string | null; at: string; ai?: boolean };

const isKo = (s: string | null) => !!s && /[가-힣]/.test(s);
const when = (iso: string) => new Date(iso).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul', month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' });
const lastAsk = (r: DbReq) => Math.max(0, ...(r.questions ?? []).map((x) => Date.parse(x.created_at)));
const lastReply = (r: DbReq) => Math.max(0, ...(r.replies ?? []).map((x) => Date.parse(x.sent_at)));
// 빨간 점: 대기 중인데 병원 답장이 없거나, 마지막 글이 환자 질문
const unread = (r: DbReq) => (r.status === 'pending' && !(r.replies ?? []).length) || lastAsk(r) > lastReply(r);
// 답하지 않은 첫 환자 글 시각 (대기 시간 시작점): 마지막 답장 뒤의 첫 질문, 답장이 없는 대기 요청은 요청 시각
const waitingSince = (r: DbReq): string | null => {
  const lr = lastReply(r);
  const q = (r.questions ?? []).filter((x) => Date.parse(x.created_at) > lr).sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at))[0];
  if (q) return q.created_at;
  if (r.status === 'pending' && !(r.replies ?? []).length) return r.created_at;
  return null;
};
const sub = (r: DbReq) =>
  (r.status === 'proposed' && r.confirmed_slot ? `시간 제안함 ${slotLabel(r.confirmed_slot)}`
    : r.status === 'confirmed' && r.confirmed_slot ? `확정 ${slotLabel(r.confirmed_slot)}`
    : r.preferred_slots[0] ? `희망 ${slotLabel(r.preferred_slots[0])}` : ST[r.status])
  + (r.visa_needed ? ' · 예약확인서 필요' : '');

function messages(r: DbReq): Msg[] {
  // 번역이 비었을 때: 한국어 상담이면 번역할 필요 없음(11/30), 동의가 있으면 실패한 것 → 서버가 다시 번역 중, 없으면 원문만 (11/27)
  const ko = isKoConsult(r.lang);
  const missing = r.translation_allowed ? TR_RETRYING : '(번역 동의 없음 — 원문만)';
  const tr = (t: string | null, orig: string | null) => t || (ko || isKo(orig) ? null : missing);
  const staffMissing = ko ? TR_KO_CONSULT
    : r.translation_allowed ? `${TR_RETRYING} (지금은 환자에게 한국어 원문)` : '(번역 동의 없음 — 환자에게 한국어 원문)';
  const first: Msg[] = r.message_original ? [{ from: 'patient', main: r.message_original, sub: tr(r.message_translated, r.message_original), at: r.created_at }] : [];
  const rest: Msg[] = [
    ...(r.replies ?? []).map((x) => ({ from: 'staff' as const, main: x.text_ko, sub: x.text_translated || staffMissing, at: x.sent_at, ai: !!x.ai_draft })),
    ...(r.questions ?? []).map((x) => ({ from: 'patient' as const, main: x.text_original, sub: tr(x.text_translated, x.text_original), at: x.created_at })),
  ].sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
  return [...first, ...rest];
}

export default function ConsultChat({ rev, onExpired, onChanged }: { rev: number; onExpired: () => void; onChanged: () => void }) {
  const [list, setList] = useState<DbReq[] | null>(null);
  const [error, setError] = useState(false);
  const [sel, setSel] = useState<string | null>(null);
  const selRef = useRef(sel); // AI 초안을 기다리는 사이 다른 상담을 골랐는지 볼 때
  selRef.current = sel;
  const [text, setText] = useState('');
  const [confirming, setConfirming] = useState(false);
  const [aiDraft, setAiDraft] = useState(false); // 답장 칸 글이 AI 초안에서 시작했는지
  const [drafting, setDrafting] = useState(false);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ ok: boolean; msg: string } | null>(null);
  // 처리 창은 연 때의 요청을 그대로 들고 있음 — 목록이 바뀌어도 다른 환자를 확정·거절하지 않게 (11/30 검증)
  const [open, setOpen] = useState<{ req: DbReq; mode: ActionMode } | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const { hours, now } = useClinicClock();
  const waitMin = (r: DbReq) => { const since = waitingSince(r); return since ? clinicMinutes(since, now, hours) : null; };

  const load = useCallback(async () => {
    try {
      const rows = await loadOpenRequests();
      setList(rows);
      setError(false);
      // 동의가 있는데 번역이 빠진 글이 있으면 서버에 다시 번역을 맡기고, 된 게 있으면 다시 불러옴
      const gap = rows.some((r) => r.translation_allowed && messages(r).some((m) => m.sub?.startsWith(TR_RETRYING)));
      if (gap && (await retryTranslations())) setList(await loadOpenRequests());
    } catch (e) { if (e instanceof Expired) onExpired(); else setError(true); }
  }, [onExpired]);
  useEffect(() => { if (readStaffToken()) load(); }, [load, rev]);

  // 보는 요청은 id로 고정: 처음엔 첫 줄을 골라 두고, 30초 새로고침·확정으로 목록 순서가 바뀌어도 그대로 (11/30 검증 —
  // 전에는 "첫 줄"을 보던 중 목록이 바뀌면 다른 환자로 바뀌고, 쓰던 답장·확인 단계가 그 환자에게 갔음)
  useEffect(() => { if (list?.length && sel === null) setSel(list[0].id); }, [list, sel]);
  // 보던 요청이 목록에서 빠지면(환자 취소·거절·방문 처리 등) 쓰던 글·확인 단계를 비우고 고르지 않은 상태로
  useEffect(() => {
    if (list && sel !== null && !list.some((r) => r.id === sel)) { setSel(null); setText(''); setAiDraft(false); setConfirming(false); }
  }, [list, sel]);
  const cur = useMemo(() => list?.find((r) => r.id === sel) ?? null, [list, sel]);
  const msgs = useMemo(() => (cur ? messages(cur) : []), [cur]);
  useEffect(() => { if (box.current) box.current.scrollTop = box.current.scrollHeight; }, [msgs]);

  const pick = (id: string) => { setSel(id); setText(''); setAiDraft(false); setConfirming(false); setNote(null); };

  // AI 초안: 답장 칸에 넣기만 함. 직원이 직접 쓴 글이 있으면 덮어쓰지 않음 (AI 초안이면 다시 만들기)
  const draft = async () => {
    if (!cur) return;
    const id = cur.id;
    setDrafting(true); setNote(null);
    try {
      const res = await call<{ text: string }>(`/tenant/booking-requests/${id}/reply-draft`, { method: 'POST' });
      if (selRef.current !== id) return; // 그 사이 다른 상담을 골랐으면 버림
      setText(res.text); setAiDraft(true);
      setNote({ ok: true, msg: 'AI 초안을 넣었어요. 내용을 확인·수정한 뒤 보내 주세요' });
    } catch (e) {
      if (e instanceof Expired) { onExpired(); return; }
      setNote({ ok: false, msg: 'AI 초안을 만들지 못했어요: ' + errText((e as Error).message) });
    } finally {
      setDrafting(false);
    }
  };

  const send = async () => {
    if (!cur) return;
    setBusy(true); setNote(null);
    try {
      await call(`/tenant/booking-requests/${cur.id}/replies`, { method: 'POST', body: JSON.stringify({ text: text.trim(), ai_draft: aiDraft }) });
      setText(''); setAiDraft(false); setConfirming(false);
      setNote({ ok: true, msg: '답장을 보냈어요 (DB 저장)' });
      await load();
    } catch (e) {
      if (e instanceof Expired) { onExpired(); return; }
      setNote({ ok: false, msg: '보내지 못했어요: ' + errText((e as Error).message) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="card card-wide">
      <header className="card-head">
        <span className="badge badge-live">실제</span>
        <h3>상담 채팅</h3>
        <span className="mini">{list ? `대화 ${list.length}개 · 답할 것 ${list.filter(unread).length}개 · 위급 ${list.filter((r) => { const m = waitMin(r); return m != null && waitLevel(m) === 'urgent'; }).length}개` : error ? '서버에서 불러오지 못했어요' : '불러오는 중…'}</span>
      </header>
      <WaitLegend known={hours.known} />

      <div className="chat">
        <div className="chat-list" role="listbox" aria-label="상담 목록">
          {list?.length ? list.map((r) => {
            const wm = waitMin(r);
            return (
            <button key={r.id} type="button" role="option" aria-selected={cur?.id === r.id}
              className={`chat-item${cur?.id === r.id ? ' is-on' : ''}${wm != null ? ` wait-edge-${waitLevel(wm)}` : ''}`} onClick={() => pick(r.id)}>
              <span className="chat-item-top"><b>{reqId(r)} · {reqWho(r)}</b>{wm != null && <WaitBadge min={wm} />}</span>
              <span>{reqTitle(r)} <span className={`st-chip st-${r.status}`}>{ST[r.status]}</span></span>
              <small>{sub(r)}</small>
            </button>
            );
          }) : <p className="mini chat-empty">{list ? '대화가 없어요' : '불러오는 중…'}</p>}
        </div>

        {cur ? (
          <div className="chat-thread">
            <div className="chat-head">
              <div>
                <b>{reqId(cur)} · {reqTitle(cur)} {waitMin(cur) != null && <WaitBadge min={waitMin(cur)!} />}</b>
                <small>{reqWho(cur)} · {sub(cur)}</small>
              </div>
              <div className="day-acts">
                {(ACTIONS[cur.status] ?? []).map((a) => (
                  <button key={a.mode} type="button" className={a.mode === 'reject' || a.mode === 'no_show' ? 'btn-ghost is-danger' : a.mode === 'confirm' || a.mode === 'visited' ? 'btn' : 'btn-ghost'}
                    onClick={() => { setNote(null); setOpen({ req: cur, mode: a.mode }); }}>{a.label}</button>
                ))}
              </div>
            </div>
            <div className="chat-sum">
              <b>요약</b> {cur.message_translated || cur.message_original || '메시지 없음'}
              <span className="chat-chips">
                {[reqTitle(cur), `희망일 ${cur.preferred_slots.length}개`, cur.visa_needed ? '비자 서류' : '비자 불필요'].map((t) => <span key={t} className="chip">{t}</span>)}
              </span>
            </div>
            <div className="chat-msgs" ref={box}>
              {msgs.length ? msgs.map((m, i) => (
                <div key={i} className={`msg msg-${m.from}`}>
                  <p>{m.main}</p>
                  {m.sub && <small>{m.from === 'patient' ? `번역: ${m.sub}` : `환자에게 보이는 글: ${m.sub}`}</small>}
                  <time>{m.from === 'patient' ? '환자' : m.ai ? '병원 · AI 초안을 직원이 확인' : '병원'} · {when(m.at)}</time>
                </div>
              )) : <p className="mini">아직 주고받은 글이 없어요</p>}
            </div>
            {note && <p className={note.ok ? 'dlg-toast' : 'dlg-err'} role="status">{note.msg}</p>}
            {confirming ? (
              <div className="chat-confirm">
                <p><b>환자에게 보낼까요?</b></p>
                <p className="chat-confirm-text">{text.trim()}</p>
                {aiDraft && <p className="mini">AI 초안에서 시작한 글이에요. 의료 판단·금액·확정 약속이 없는지 한 번 더 봐 주세요</p>}
                <p className="mini">보내면 되돌릴 수 없어요. 번역은 서버가 해서 환자 언어로 보여요 (번역이 안 되면 한국어 원문)</p>
                <div className="day-acts">
                  <button type="button" className="btn-ghost" onClick={() => setConfirming(false)} disabled={busy}>고치기</button>
                  <button type="button" className="btn" onClick={send} disabled={busy}>{busy ? '보내는 중…' : '보내기'}</button>
                </div>
              </div>
            ) : (
              <form className="chat-input" onSubmit={(e) => { e.preventDefault(); if (text.trim()) setConfirming(true); }}>
                <textarea value={text} onChange={(e) => { setText(e.target.value); if (!e.target.value.trim()) setAiDraft(false); }} rows={2} maxLength={1000}
                  placeholder="한국어로 입력하면 환자 언어로 번역돼 보내져요" aria-label="답장"
                  onKeyDown={(e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && text.trim()) setConfirming(true); }} />
                <button type="button" className="btn-ghost" onClick={draft}
                  disabled={drafting || !cur.translation_allowed || (!!text.trim() && !aiDraft)}
                  title={!cur.translation_allowed ? '번역(해외 AI) 동의가 없는 요청은 AI 초안을 쓸 수 없어요'
                    : text.trim() && !aiDraft ? '직접 쓴 글이 있으면 AI 초안으로 덮어쓰지 않아요' : '요청서·환자 글로 답장 초안을 만들어요 (보내지 않음)'}>
                  {drafting ? 'AI 작성 중…' : aiDraft ? 'AI 다시' : 'AI 초안'}
                </button>
                <button type="submit" className="btn" disabled={!text.trim()}>보내기</button>
              </form>
            )}
          </div>
        ) : <div className="chat-thread"><p className="mini">왼쪽에서 상담을 골라 주세요</p></div>}
      </div>
      <p className="mini">AI 초안은 시술 횟수·효과 같은 의료 판단과 금액을 쓰지 않아요. 환자에게 가는 글은 직원이 확인해야 발송되고, 예약 확정도 직원이 눌러야 돼요</p>

      {open && (
        <ActionDialog req={open.req} mode={open.mode} onExpired={onExpired} onClose={() => { setOpen(null); load(); }}
          onDone={(msg) => { setOpen(null); if (msg) setNote({ ok: true, msg }); onChanged(); }} />
      )}
    </section>
  );
}
