import { Fragment, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { BotIcon, CopyIcon, ThumbIcon } from './icons';
import { withFade } from '../../components/fade';
import { AnswerText, ChatCards } from './ChatCards';
import { kstDay, longDate, msgTime } from './time';
import { useLocalized } from '../../lib/common';
import type { ChatMessage, Chip, Conversation } from './types';

// 테스트용: 답 옆에 걸린 시간(초). 개발 서버(npm run dev)에서는 켜지고, 배포 빌드는 VITE_SHOW_CHAT_TIMING=true일 때만
const SHOW_TIMING = import.meta.env.DEV || import.meta.env.VITE_SHOW_CHAT_TIMING === 'true';
const secs = (ms: number) => `${(ms / 1000).toFixed(1)}s`;

/** 답을 기다리는 동안 흐르는 초 (질문 시각 기준) */
function PendingTimer({ since }: { since: string }) {
  const [ms, setMs] = useState(() => Date.now() - Date.parse(since));
  useEffect(() => {
    const id = window.setInterval(() => setMs(Date.now() - Date.parse(since)), 100);
    return () => window.clearInterval(id);
  }, [since]);
  return <span className="chat-timing">⏱ {secs(Math.max(0, ms))}</span>;
}

interface Props {
  conversation: Conversation;
  onChip: (chip: Chip) => void;
  onRetry: () => void; // 지난 대화 불러오기 다시 시도
}

function BotActions({ text }: { text: string }) {
  const { t } = useTranslation();
  const [copied, setCopied] = useState(false);
  const [liked, setLiked] = useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // 복사 권한이 없으면 무시
    }
  };

  return (
    <div className="chat-msg-actions">
      <button type="button" className="chat-icon-button" onClick={copy} aria-label={t('chat.copy')}>
        <CopyIcon />
      </button>
      <button type="button" className="chat-icon-button" aria-pressed={liked} onClick={() => setLiked(!liked)} aria-label={t('chat.like')}>
        <ThumbIcon />
      </button>
      <span className="chat-copied" role="status">
        {copied ? t('chat.copied') : ''}
      </span>
    </div>
  );
}

export function ChatMessages({ conversation, onChip, onRetry }: Props) {
  const { t, i18n } = useTranslation();
  const text = useLocalized(); // 예시 데이터는 한국어 화면에서 한국어, 그 밖에는 영어
  const navigate = useNavigate();
  const end = useRef<HTMLDivElement>(null);
  const msgs = conversation.messages;

  // 새 메시지가 오면 맨 아래로
  useEffect(() => {
    end.current?.scrollIntoView({ block: 'end' });
  }, [conversation.id, msgs.length, msgs[msgs.length - 1]?.pending, Math.floor((msgs[msgs.length - 1]?.draft?.length ?? 0) / 40)]); // AI 답이 "준비 중"을 대신할 때도 · 답 글이 흘러 들어와 길어질 때도 (40자마다)

  const isLastBot = (m: ChatMessage) => m === msgs[msgs.length - 1];

  return (
    <div className="chat-log" role="log" aria-live="polite">
      {conversation.sample && <p className="chat-sample-note">{t('chat.sampleNote')}</p>}
      {/* 회원의 지난 대화: 메시지를 불러오는 중 / 실패 */}
      {conversation.remote &&
        (conversation.loadFailed ? (
          <p className="chat-sample-note" role="alert">
            {t('chat.loadFailed')}{' '}
            <button type="button" className="chat-retry" onClick={onRetry}>
              {t('chat.retry')}
            </button>
          </p>
        ) : (
          <p className="chat-pending">{t('chat.loadingHistory')}</p>
        ))}
      {msgs.map((m, i) => {
        const showDay = i === 0 || kstDay(m.at) !== kstDay(msgs[i - 1].at);
        return (
          <Fragment key={m.id}>
            {showDay && (
              <div className="chat-day">
                <span>{longDate(m.at, i18n.language)}</span>
              </div>
            )}
            <div className={`chat-msg is-${m.role}`}>
              {m.role === 'bot' && (
                <span className="chat-avatar" aria-hidden="true">
                  <BotIcon />
                </span>
              )}
              <div className="chat-msg-body">
                <div className={m.failed ? 'chat-bubble is-failed' : 'chat-bubble'}>
                  {m.pending && m.draft ? (
                    <div className="chat-streaming">
                      <AnswerText text={m.draft} />
                    </div>
                  ) : m.pending ? (
                    <p className="chat-pending" aria-live="polite">
                      {m.step && m.step !== 'thinking' ? t(`chat.progress.${m.step}`, { defaultValue: t('chat.api.thinking') }) : t('chat.api.thinking')}
                      {SHOW_TIMING && <> <PendingTimer since={m.at} /></>}
                    </p>
                  ) : m.ai !== undefined && m.role === 'bot' ? (
                    <AnswerText text={text(m.text)} />
                  ) : (
                    <p>{text(m.text)}</p>
                  )}
                  {m.cards && <ChatCards cards={m.cards} />}
                  {SHOW_TIMING && m.elapsedMs !== undefined && (
                    <p className="chat-timing" title="테스트용: 질문을 보낸 뒤 답(또는 오류)을 받기까지 걸린 시간">⏱ {secs(m.elapsedMs)}</p>
                  )}
                  {(m.ai || m.medicalNotice) && (
                    <p className="chat-ai-note">
                      {m.ai && <span className="chat-ai-badge">{t('chat.api.aiGenerated')}</span>}
                      {m.medicalNotice && <span>{t('chat.api.medicalNotice')}</span>}
                    </p>
                  )}
                  {m.chips && (
                    <div className="chat-chips">
                      {m.chips.map((c) => (
                        <button
                          key={text(c.label)}
                          type="button"
                          // 지난 질문의 버튼은 링크만 계속 쓸 수 있다
                          disabled={c.action.kind !== 'link' && !isLastBot(m)}
                          onClick={() => (c.action.kind === 'link' ? ((to: string) => withFade(() => navigate(to)))(c.action.to) : onChip(c))}
                        >
                          {text(c.label)}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
                <time className="chat-time" dateTime={m.at}>
                  {msgTime(m.at)}
                </time>
                {m.role === 'bot' && i > 0 && !m.pending && <BotActions text={text(m.text)} />}
              </div>
            </div>
          </Fragment>
        );
      })}
      <div ref={end} />
    </div>
  );
}
