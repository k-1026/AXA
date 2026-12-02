// 떠 있는 챗봇 (12/1 제안서 · docs/챗봇-옆패널-화면따라가기-제안서-2026-12-01.md)
// - 닫힘: 오른쪽 아래 버튼. 열림: 넓은 화면(≥1024px)은 오른쪽 패널(본문을 밀어 좁힘), 그보다 좁으면 아래에서 올라오는 시트
// - 대화는 /chatbot 화면과 같은 메모리(useConversations)라 화면을 넘겨도 그대로. 마지막 대화를 /chatbot과 같이 기억(chat.last@계정)
// - 숨기는 화면: /chatbot(전체 화면 챗봇) · /booking(병원 상담) · /aftercare(사후관리) — 이미 채팅 화면
// - 화면 따라가기: 요청서 초안 카드가 오면(패널이 열려 있을 때) 자동 재생, 재생 중에는 단계 표시 · 모바일은 시트를 작게
// - 광고 없음 (챗봇 영역, docs/compliance.md)
import { useEffect, useRef, useState } from 'react';
import { Link, useMatch, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../../components/auth';
import { readSessionSetting, writeSessionSetting } from '../../components/storage';
import { useHospitals } from '../hospital/useHospitals';
import { ChatMessages } from './ChatMessages';
import { ChatComposer } from './ChatComposer';
import { BotIcon, CloseIcon, MenuIcon, PlusIcon, ExpandIcon, ShrinkIcon } from './icons';
import { useConversations } from './useConversations';
import { ChatSidebar } from './ChatSidebar';
import { dotDate } from './time';
import type { Conversation } from './types';
import { withFade } from '../../components/fade';
import { currentStep, setReplayNavigator, startReplay, stepsOf, stopReplay, useReplay, webHospitalId, type ReplayCard } from './replay';

const OPEN_KEY = 'chat.dockOpen';
const BIG_KEY = 'chat.dockBig'; // 크게 보기 (탭 저장소)

export function ChatDock() {
  const navigate = useNavigate();
  // 재생이 주소를 옮길 수 있게 (라우터는 여기 있음)
  useEffect(() => {
    setReplayNavigator((to) => withFade(() => navigate(to))); // 병원 → 예약 화면 이동을 페이드로 (12/1)
    return () => setReplayNavigator(null);
  }, [navigate]);

  // 훅은 매번 같은 순서로 다 불러야 함 — `a || b || c`로 쓰면 /chatbot에서 뒤 두 개를 건너뛰어 화면이 하얗게 멈췄음 ("크게 보기" 뒤, 12/1)
  const onChatbot = useMatch('/chatbot/*');
  const onConsult = useMatch('/booking');
  const onAftercare = useMatch('/aftercare');
  const hidden = !!(onChatbot || onConsult || onAftercare);
  const { user } = useAuth();
  const replay = useReplay();
  const [open, setOpenState] = useState(() => readSessionSetting(OPEN_KEY) === '1');
  const setOpen = (v: boolean) => {
    setOpenState(v);
    writeSessionSetting(OPEN_KEY, v ? '1' : null);
  };
  // 재생이 시작되면 패널을 엶 (/chatbot에서 [화면에서 같이 보기]를 눌러 넘어온 경우 포함)
  useEffect(() => {
    if (replay?.status === 'playing' && !open) setOpen(true);
  }, [replay?.key, replay?.status]); // eslint-disable-line react-hooks/exhaustive-deps

  // 넓은 화면에서 패널이 열리면 본문을 밀어 좁힘 (styles.css html.dock-open)
  const shown = !hidden && open && !!user;
  useEffect(() => {
    document.documentElement.classList.toggle('dock-open', shown);
    window.dispatchEvent(new Event('resize')); // 지도 등 크기 다시 계산
    return () => document.documentElement.classList.remove('dock-open');
  }, [shown]);

  // 닫힌 버튼이 보이는 동안: 페이지 맨 아래(푸터)에 버튼만큼 여백 → 끝까지 내리면 마지막 내용이 버튼 위로 (12/2)
  const fabShown = !hidden && !open;
  useEffect(() => {
    document.documentElement.classList.toggle('has-fab', fabShown);
    return () => document.documentElement.classList.remove('has-fab');
  }, [fabShown]);

  if (hidden) return null;
  if (!open) return <DockFab onOpen={() => setOpen(true)} />;
  return user ? <DockPanel onClose={() => setOpen(false)} /> : <DockLogin onClose={() => setOpen(false)} />;
}

// 떠 있는 버튼 (12/2): 페이지를 내리면 글자를 접고 동그란 아이콘만 → 본문 버튼을 덜 가림. 맨 위 근처로 오면 다시 글자
// 멈췄을 때 다시 펴지 않음 — 펴지는 순간 누르려던 버튼을 다시 가려서
const COMPACT_AFTER = 80; // px
function DockFab({ onOpen }: { onOpen: () => void }) {
  const { t } = useTranslation();
  const [compact, setCompact] = useState(() => window.scrollY > COMPACT_AFTER);
  useEffect(() => {
    let raf = 0;
    const onScroll = () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => setCompact(window.scrollY > COMPACT_AFTER));
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => { window.removeEventListener('scroll', onScroll); cancelAnimationFrame(raf); };
  }, []);
  const label = t('dock.open');
  return (
    <button type="button" className={compact ? 'chat-dock-fab is-compact' : 'chat-dock-fab'} onClick={onOpen}
      aria-label={label} title={compact ? label : undefined}>
      <BotIcon />
      <span className="chat-dock-fab-label" aria-hidden="true">{label}</span>
    </button>
  );
}

function DockLogin({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();
  return (
    <aside className="chat-dock is-login" aria-label={t('dock.title')}>
      <div className="chat-dock-head">
        <strong>{t('dock.title')}</strong>
        <button type="button" className="chat-icon-button" onClick={onClose} aria-label={t('dock.close')}><CloseIcon /></button>
      </div>
      <p className="chat-dock-login">{t('dock.login')}</p>
      <Link to="/login" className="chat-dock-login-btn" onClick={onClose}>{t('header.login')}</Link>
    </aside>
  );
}

function DockPanel({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();
  const { account } = useAuth();
  const lastKey = `chat.last@${account}`; // /chatbot 화면과 같은 기억 → "크게 보기"·돌아오기가 같은 대화
  const [id, setIdState] = useState<string | undefined>(() => readSessionSetting(lastKey) ?? undefined);
  const setId = (v: string | undefined) => {
    setIdState(v);
    writeSessionSetting(lastKey, v ?? null);
  };
  useEffect(() => setIdState(readSessionSetting(lastKey) ?? undefined), [lastKey]); // 계정이 바뀌면
  const chat = useConversations(id, { setId });
  const active = chat.active;
  const replay = useReplay();
  const step = currentStep(replay);
  const playing = replay?.status === 'playing';
  const hs = useHospitals();
  const items = hs.status === 'ready' ? hs.data.items : undefined;

  // 없는 대화(지워짐) → 새 채팅
  useEffect(() => {
    if (chat.notFound) setId(undefined);
  }, [chat.notFound]); // eslint-disable-line react-hooks/exhaustive-deps
  // 서버 id가 생기면(첫 답) 그 id로 기억 — 새로고침해도 서버에서 그 대화를 다시 불러옴 (/chatbot 주소와 같은 규칙)
  useEffect(() => {
    if (id && active?.id === id && active.serverId && active.serverId !== id) setId(active.serverId);
  }, [id, active?.id, active?.serverId]); // eslint-disable-line react-hooks/exhaustive-deps

  // 요청서 초안이 "방금" 도착하면 자동 재생 (패널이 열려 있는 동안 받은 답만 — 지난 대화를 열 때는 재생하지 않음)
  const waiting = useRef(new Set<string>());
  useEffect(() => {
    if (!active) return;
    for (const m of active.messages) {
      if (m.pending) { waiting.current.add(m.id); continue; }
      if (!waiting.current.delete(m.id)) continue;
      const card = m.cards?.find((c): c is ReplayCard => c.type === 'booking_draft' || c.type === 'booking_form');
      if (!card) continue;
      const webId = webHospitalId(items, card.data.hospital_id);
      // 빈칸이 있는 예약 폼은 자동으로 넘기지 않음 — 채팅 안 선택지에서 고른 뒤 환자가 버튼으로 넘어감 (12/2)
      if (card.type === 'booking_form' && card.data.missing.length > 0) continue;
      if (webId) void startReplay(card, webId);
    }
  }, [active, items]);

  // 단계 표시: 이 재생에 나오는 단계만 (예약 폼이면 사용자가 말한 칸까지 + "나머지는 직접")
  const steps = replay ? stepsOf(replay) : [];

  // 크게 보기 (12/1): 주소를 바꾸지 않고 패널을 화면 전체로 → [작게 보기]로 원래 패널. 넓은 화면은 대화 목록이 왼쪽에 늘 보임
  // 화면 따라가기가 시작되면 작게 (뒤 화면이 보여야 하므로)
  const [big, setBigState] = useState(() => readSessionSetting(BIG_KEY) === '1');
  const setBig = (v: boolean) => {
    setBigState(v);
    writeSessionSetting(BIG_KEY, v ? '1' : null);
  };
  useEffect(() => {
    if (playing) setBig(false);
  }, [playing]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    document.documentElement.classList.toggle('dock-big', big);
    return () => document.documentElement.classList.remove('dock-big');
  }, [big]);

  // 지난 대화: 햄버거 메뉴 → 패널 안 서랍 (/chatbot 화면의 대화 목록과 같은 목록, 12/1)
  const [drawer, setDrawer] = useState(false);
  const [deleting, setDeleting] = useState<Conversation | null>(null);
  // Esc: 서랍이 열려 있으면 서랍, 아니면 크게 보기를 닫음
  useEffect(() => {
    if (!drawer && !big) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      if (drawer) setDrawer(false);
      else setBig(false);
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [drawer, big]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <aside className={`chat-dock${playing || replay?.status === 'waiting' ? ' is-mini' : ''}${big ? ' is-big' : ''}`} aria-label={t('dock.title')}>
      <div className={drawer ? 'chat-app chat-dock-app is-drawer-open' : 'chat-app chat-dock-app'}>
        <ChatSidebar
          mode={chat.mode}
          activeId={active?.id}
          search={chat.search}
          onNew={() => { chat.startNew(); setDrawer(false); }}
          onSelect={(cid) => { chat.select(cid); setDrawer(false); }}
          onDelete={(c) => { setDeleting(c); setDrawer(false); }}
          onClose={() => setDrawer(false)}
        />
        <div className="chat-scrim" onClick={() => setDrawer(false)} aria-hidden="true" />
        <div className="chat-dock-main">
        <div className="chat-dock-head">
          <button type="button" className="chat-icon-button" onClick={() => setDrawer(true)} aria-label={t('chat.openMenu')} aria-expanded={drawer}>
            <MenuIcon />
          </button>
          <span className="chat-dock-icon" aria-hidden="true"><BotIcon /></span>
          <strong>{t('chat.title')}</strong>
          <button type="button" className="chat-icon-button" onClick={chat.startNew} aria-label={t('chat.new')} title={t('chat.new')}><PlusIcon /></button>
          <button type="button" className="chat-dock-expand" onClick={() => setBig(!big)} aria-pressed={big} title={t(big ? 'dock.shrink' : 'dock.expand')}>
            {big ? <ShrinkIcon /> : <ExpandIcon />}
            <span className="chat-dock-expand-label">{t(big ? 'dock.shrink' : 'dock.expand')}</span>
          </button>
          <button type="button" className="chat-icon-button" onClick={() => { stopReplay(); setBig(false); onClose(); }} aria-label={t('dock.close')}><CloseIcon /></button>
        </div>

        {replay && replay.status !== 'sent' && (
          <div className="chat-dock-replay" role="status" aria-live="polite">
            <p>
              <span className="ai-badge">{t('replay.agent')}</span>{' '}
              {t(replay.status !== 'waiting' ? 'replay.playingNow' : replay.missing.length ? 'replay.waitingMissing' : 'replay.waiting')}
            </p>
            <ol>
              {steps.map((s) => (
                <li key={s} className={s === step ? 'is-now' : steps.indexOf(s) < steps.indexOf(step ?? 'hospital') ? 'is-done' : undefined}>
                  {t(`replay.step.${s}`)}
                </li>
              ))}
            </ol>
            {replay.slots.length > 1 && <p className="chat-dock-replay-note">{t('replay.moreSlots', { slots: replay.slots.slice(1).join(', ') })}</p>}
            <button type="button" className="chat-dock-replay-stop" onClick={stopReplay}>{t('replay.stop')}</button>
          </div>
        )}

        {deleting && (
          <div className="chat-delete-confirm" role="alert">
            <p>{t('chat.confirmDelete', { title: dotDate(deleting.createdAt) })}</p>
            <button type="button" onClick={() => setDeleting(null)}>{t('chat.cancel')}</button>
            <button type="button" className="is-danger" onClick={() => { chat.remove(deleting.id); setDeleting(null); }}>{t('chat.delete')}</button>
          </div>
        )}
        {chat.error && (
          <div className="chat-delete-confirm" role="alert">
            <p>{chat.error}</p>
            <button type="button" onClick={chat.dismissError}>{t('chat.dismiss')}</button>
          </div>
        )}
        {active && <ChatMessages conversation={active} onChip={(c) => chat.choose(c.label, c.action)} onRetry={() => chat.retryLoad(active.id)} />}
        <ChatComposer busy={chat.busy} onSend={chat.send} onTopic={(topic) => chat.choose(t(`chat.topic.${topic}`), { kind: 'topic', topic })} />
        </div>
      </div>
    </aside>
  );
}
