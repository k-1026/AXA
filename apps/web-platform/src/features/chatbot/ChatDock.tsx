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
import { BotIcon, CloseIcon, PlusIcon } from './icons';
import { useConversations } from './useConversations';
import { currentStep, replayKey, setReplayNavigator, startReplay, stopReplay, useReplay, webHospitalId, type Step } from './replay';

const OPEN_KEY = 'chat.dockOpen';
const STEPS: Step[] = ['hospital', 'date', 'time', 'dept', 'language', 'nationality', 'consent'];

export function ChatDock() {
  const navigate = useNavigate();
  // 재생이 주소를 옮길 수 있게 (라우터는 여기 있음)
  useEffect(() => {
    setReplayNavigator((to) => navigate(to));
    return () => setReplayNavigator(null);
  }, [navigate]);

  const hidden = !!useMatch('/chatbot/*') || !!useMatch('/booking') || !!useMatch('/aftercare');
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

  if (hidden) return null;
  if (!open) {
    return (
      <button type="button" className="chat-dock-fab" onClick={() => setOpen(true)}>
        <BotIcon />
        <FabLabel />
      </button>
    );
  }
  return user ? <DockPanel onClose={() => setOpen(false)} /> : <DockLogin onClose={() => setOpen(false)} />;
}

function FabLabel() {
  const { t } = useTranslation();
  return <span>{t('dock.open')}</span>;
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
      const card = m.cards?.find((c) => c.type === 'booking_draft');
      if (card?.type !== 'booking_draft') continue;
      const webId = webHospitalId(items, card.data.hospital_id);
      if (webId) void startReplay(replayKey(card.data), card.data, webId);
    }
  }, [active, items]);

  // 마지막 단계(동의): 패널의 요청서 카드 동의 칸으로 스크롤 + 강조
  const body = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (step !== 'consent') return;
    const boxes = body.current?.querySelectorAll<HTMLElement>('.chat-card-consents');
    const box = boxes?.[boxes.length - 1];
    if (!box) return;
    box.scrollIntoView({ behavior: 'smooth', block: 'center' });
    box.classList.add('is-ai-target');
    const tm = window.setTimeout(() => box.classList.remove('is-ai-target'), 2500);
    return () => window.clearTimeout(tm);
  }, [step, replay?.key]);

  const expandTo = id ? `/chatbot/${active?.serverId ?? id}` : '/chatbot';
  return (
    <aside className={`chat-dock${playing ? ' is-mini' : ''}`} aria-label={t('dock.title')}>
      <div className="chat-app chat-dock-app" ref={body}>
        <div className="chat-dock-head">
          <span className="chat-dock-icon" aria-hidden="true"><BotIcon /></span>
          <strong>{t('chat.title')}</strong>
          <button type="button" className="chat-icon-button" onClick={chat.startNew} aria-label={t('chat.new')} title={t('chat.new')}><PlusIcon /></button>
          <Link to={expandTo} className="chat-dock-expand" onClick={onClose}>{t('dock.expand')}</Link>
          <button type="button" className="chat-icon-button" onClick={() => { stopReplay(); onClose(); }} aria-label={t('dock.close')}><CloseIcon /></button>
        </div>

        {replay && replay.status !== 'sent' && (
          <div className="chat-dock-replay" role="status" aria-live="polite">
            <p>
              <span className="ai-badge">{t('replay.agent')}</span>{' '}
              {t(replay.status === 'waiting' ? 'replay.waiting' : 'replay.playingNow')}
            </p>
            <ol>
              {STEPS.map((s) => (
                <li key={s} className={s === step ? 'is-now' : STEPS.indexOf(s) < STEPS.indexOf(step ?? 'hospital') ? 'is-done' : undefined}>
                  {t(`replay.step.${s}`)}
                </li>
              ))}
            </ol>
            {replay.slots.length > 1 && <p className="chat-dock-replay-note">{t('replay.moreSlots', { slots: replay.slots.slice(1).join(', ') })}</p>}
            <button type="button" className="chat-dock-replay-stop" onClick={stopReplay}>{t('replay.stop')}</button>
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
    </aside>
  );
}
