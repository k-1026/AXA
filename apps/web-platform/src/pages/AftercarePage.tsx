import { useEffect, useLayoutEffect, useRef, useState, type ChangeEvent, type FormEvent, type KeyboardEvent as ReactKeyboardEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { CloseIcon, MenuIcon, SendIcon } from '../features/chatbot/icons';
import { useLocalized } from '../lib/common';
import { useVisualViewport } from '../features/chatbot/useVisualViewport';
import { InfoIcon } from '../features/mypage/icons';
import { HospitalThumb } from '../features/consult/HospitalThumb';
import { bookingDateFull } from '../features/consult/format';
import { AftercareSidebar } from '../features/aftercare/AftercareSidebar';
import { AftercareMessages } from '../features/aftercare/AftercareMessages';
import { useAftercare } from '../features/aftercare/useAftercare';
import type { Attachment } from '../features/aftercare/types';
import type { AftercareHandoff } from '../features/chatbot/ChatCards';
import { useMarkSeenOn } from '../features/notifications/NotificationsProvider';

const MAX_FILES = 4;
const MAX_BYTES = 50 * 1024 * 1024; // 파일 1개당 50MB

// 사후 관리: 방문을 마친 예약(진료·시술)마다 그 병원 의료진과 대화. 상태 사진·영상 첨부 가능
export function AftercarePage() {
  useMarkSeenOn('/aftercare'); // 이 화면을 열면 이 화면의 알림은 읽은 것으로
  const { t, i18n } = useTranslation();
  const text = useLocalized();
  const care = useAftercare();
  const [drawer, setDrawer] = useState(false);
  const [draft, setDraft] = useState('');
  const [files, setFiles] = useState<Attachment[]>([]);
  const [error, setError] = useState('');
  const [sending, setSending] = useState(false); // 사진 업로드·전송 중 두 번 누르면 같은 글이 두 번 가던 것 (11/30 검증)
  const picker = useRef<HTMLInputElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  // 입력한 줄 수만큼 높이를 늘림 (상담/예약 화면과 같게 — 최대 높이는 CSS max-height, 넘으면 스크롤, 12/1)
  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${el.scrollHeight}px`;
  }, [draft]);
  useVisualViewport();

  // 보내지 않은 첨부의 임시 주소(blob:)는 화면을 떠날 때 풀어 준다 (보낸 첨부는 대화에 남아 있으므로 제외)
  const filesRef = useRef(files);
  filesRef.current = files;
  useEffect(() => () => filesRef.current.forEach((f) => URL.revokeObjectURL(f.url)), []);

  const active = care.active;

  // 챗봇 사후관리 카드에서 넘어오면 그 예약의 대화를 열고 글을 입력창에 채움 (보내기는 환자가, 결정 26)
  const location = useLocation();
  const navigate = useNavigate();
  const handoff = location.state as AftercareHandoff | null;
  useEffect(() => {
    if (!handoff?.booking) return;
    const visit = care.visits.find((v) => v.booking.serverId === handoff.booking);
    if (!visit) return; // 예약 목록을 아직 불러오는 중이면 다음 렌더에서
    care.select(visit.id);
    if (handoff.draft) setDraft(handoff.draft);
    navigate('.', { replace: true, state: null }); // 새로 고침·뒤로 가기 때 다시 채우지 않게
    // eslint-disable-next-line react-hooks/exhaustive-deps -- 넘어온 값과 방문 목록이 바뀔 때만
  }, [handoff, care.visits]);

  // 열려 있는 대화의 의료진 답변은 읽은 것으로 처리
  useEffect(() => {
    if (active?.unread) care.select(active.id);
    // care는 렌더마다 새 객체라 의존성에서 일부러 뺌 (열린 기록·안 읽은 수가 바뀔 때만 실행)
  }, [active?.id, active?.unread]);

  // 다른 기록으로 옮기면 보내지 않은 첨부는 비운다 (임시 주소도 풀어 줌)
  useEffect(() => {
    filesRef.current.forEach((f) => URL.revokeObjectURL(f.url));
    setFiles([]);
    setError('');
  }, [active?.id]);

  // 모두 검사한 뒤에 임시 주소를 만든다 (중간에 오류가 나도 풀지 않은 주소가 남지 않게)
  const pick = (e: ChangeEvent<HTMLInputElement>) => {
    const chosen = Array.from(e.target.files ?? []);
    e.target.value = '';
    const kindOf = (f: File) => (f.type.startsWith('image/') ? 'image' : f.type.startsWith('video/') ? 'video' : null);
    if (chosen.some((f) => !kindOf(f))) return setError(t('aftercare.errType'));
    // 사진은 올리기 전에 줄이므로 크기 제한은 영상만 (결정 29)
    if (chosen.some((f) => !f.type.startsWith('image/') && f.size > MAX_BYTES)) return setError(t('aftercare.errSize'));
    if (files.length + chosen.length > MAX_FILES) return setError(t('aftercare.errCount', { max: MAX_FILES }));
    const ok: Attachment[] = chosen.map((f) => ({ kind: kindOf(f)!, url: URL.createObjectURL(f), name: f.name }));
    setError('');
    setFiles([...files, ...ok]);
  };

  const removeFile = (url: string) => {
    URL.revokeObjectURL(url);
    setFiles(files.filter((f) => f.url !== url));
  };

  // Enter = 보내기, Shift+Enter = 줄바꿈 (상담/예약·챗봇과 같게). 한글 조합 중 Enter는 글자 확정이라 보내지 않음
  const onKeyDown = (e: ReactKeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key !== 'Enter' || e.shiftKey || e.nativeEvent.isComposing || e.keyCode === 229) return;
    e.preventDefault();
    e.currentTarget.form?.requestSubmit();
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (sending || (!draft.trim() && !files.length)) return;
    setSending(true);
    try {
      if (!(await care.send(draft, files))) return; // 못 보냈으면 글·첨부를 그대로 둠
      setDraft('');
      setFiles([]);
      setError('');
    } finally {
      setSending(false);
    }
  };

  return (
    <div className={drawer ? 'chat-app consult-app is-drawer-open' : 'chat-app consult-app'}>
      <AftercareSidebar
        visits={care.visits}
        activeId={active?.id}
        demo={care.mode === 'demo'}
        onSelect={(id) => {
          care.select(id);
          setDrawer(false);
        }}
        onClose={() => setDrawer(false)}
      />
      <div className="chat-scrim" onClick={() => setDrawer(false)} aria-hidden="true" />

      <section className="chat-main" aria-labelledby="aftercare-title">
        {!active ? (
          <div className="consult-start">
            <button type="button" className="chat-icon-button chat-menu-button" onClick={() => setDrawer(true)} aria-label={t('aftercare.openMenu')}>
              <MenuIcon />
            </button>
            <h1 id="aftercare-title">{t('nav.aftercare')}</h1>
            <p>{t('aftercare.what')}</p>
            <p>{t('aftercare.start')}</p>
            <Link to="/mypage/bookings" className="consult-button is-primary">
              {t('consult.manageBookings')}
            </Link>
          </div>
        ) : (
          <>
            <div className="chat-title consult-title">
              <button
                type="button"
                className="chat-icon-button chat-menu-button"
                onClick={() => setDrawer(true)}
                aria-label={t('aftercare.openMenu')}
                aria-expanded={drawer}
              >
                <MenuIcon />
              </button>
              <HospitalThumb photo={active.thread.photo} size="lg" />
              <div>
                <h1 id="aftercare-title">{text(active.thread.name)}</h1>
                <p className="consult-meta">
                  {active.booking.treatment ? text(active.booking.treatment) : t(`dept.${active.thread.dept}`)} ·{' '}
                  {t('aftercare.visitedOn', { date: bookingDateFull(active.booking.date, active.booking.time, i18n.language) })}
                </p>
              </div>
              <span className="consult-status is-visited">{t('consult.status.visited')}</span>
            </div>

            <p className="consult-notice">
              <InfoIcon />
              {t('aftercare.notice')}
            </p>

            <AftercareMessages messages={active.messages} hospital={text(active.thread.name)} sample={active.thread.sample} />

            <div className="chat-composer">
              {files.length > 0 && (
                <ul className="aftercare-pending" aria-label={t('aftercare.pending')}>
                  {files.map((f) => (
                    <li key={f.url}>
                      {f.kind === 'image' ? <img src={f.url} alt={f.name} /> : <video src={f.url} muted preload="metadata" aria-label={f.name} />}
                      <button type="button" onClick={() => removeFile(f.url)} aria-label={t('aftercare.remove', { name: f.name })}>
                        <CloseIcon />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              {(error || care.error) && (
                <p className="consult-form-error" role="alert">
                  {error || t(care.error === 'closed' ? 'aftercare.errClosed' : 'aftercare.errSend')}
                </p>
              )}
              <form className="chat-input" onSubmit={submit}>
                <input ref={picker} type="file" accept="image/*,video/*" multiple hidden onChange={pick} />
                <button type="button" className="chat-input-plus aftercare-attach" onClick={() => picker.current?.click()} aria-label={t('aftercare.attach')}>
                  <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <rect x="3.5" y="6" width="17" height="13" rx="2" />
                    <circle cx="12" cy="12.5" r="3.2" />
                    <path d="M8.5 6l1.2-2h4.6l1.2 2" />
                  </svg>
                </button>
                <textarea
                  ref={box}
                  rows={1}
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  onKeyDown={onKeyDown}
                  placeholder={t('aftercare.placeholder')}
                  aria-label={t('aftercare.placeholder')}
                  enterKeyHint="send"
                  autoComplete="off"
                  maxLength={4000} // 서버 한도 (aftercare 글 4000자, 11/30 검증)
                />
                <button type="submit" className="chat-send" disabled={sending || (!draft.trim() && !files.length)} aria-label={t('consult.send')}>
                  <SendIcon />
                </button>
              </form>
              <p className="chat-disclaimer">{t('aftercare.mediaNote')}</p>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
