import { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { LANGUAGES } from '../i18n';
import { todayKst } from '../lib/common';
import { nowKstTime } from '../features/consult/format';
import { useConsultThreads } from '../features/consult/useConsultThreads';
import { BookingConsentFields, consentReady, emptyConsent, toExtra, useResidencyCheck, type ConsentState } from '../features/consult/BookingConsentFields';
import { readSessionSetting, writeSessionSetting } from '../components/storage';
import { useAuth } from '../components/auth';
import type { AccountKey } from '../components/account';
import { bookingErrorKey } from '../features/consult/bookingErrors';
import { useHospitals } from '../features/hospital/useHospitals';
import { PushToggle } from '../features/notifications/PushToggle';
import { hospitalNames, useHospitalName } from '../features/hospital/name';
import { addDays, DAYS_AHEAD, isBookable, slotsFor } from '../features/reserve/availability';
import { recordEvent } from '../features/hospital/pageView';
import { treatmentsFor } from '../features/hospital/treatments';
import type { DepartmentKey } from '../features/hospital/types';
import { appliedPatches, currentStep, markReady, stopReplay, unmarkReady, useReplay, type Target } from '../features/chatbot/replay';
import { noteBookingSent } from '../features/chatbot/useConversations';

// 공개 URL로 배포된 화면인지 (localhost·127.0.0.1이 아니면 공개 배포로 봄) — "예시 일정 · 실제 예약 아님" 문구용
const IS_PUBLIC_DEPLOY = typeof window !== 'undefined'
  && !['localhost', '127.0.0.1', '[::1]'].includes(window.location.hostname);

// 다른 화면에 갔다 와도 고른 값 유지 (11/27): 병원별로 이 탭(sessionStorage)에만. 예약을 보내면 지움
// 지난 날짜·이미 지난 시간·예약 안 되는 시간은 다시 채우지 않음 (아래 useEffect)
// 동의 체크·체류 답은 저장하지 않음(국적만) — 제출하는 사람이 직접 체크해야 함. owner = 쓴 계정:
// 손님이 고른 시간은 로그인한 뒤에도 이어지고, A가 쓴 것은 같은 탭의 다음 사람(B·손님)에게 보이지 않음 (11/30 검증 —
// 전에는 A가 로그아웃한 뒤 B에게 A의 국적·동의 체크가 채워진 채로 제출할 수 있었음)
type Draft = { month: string; date: string; time: string; dept: DepartmentKey | ''; treatment?: string; language: string;
  nationality?: string; visa?: '' | 'yes' | 'no'; owner?: AccountKey };
const draftKey = (id?: string) => `reserveDraft.${id ?? ''}`;
function readDraft(id: string | undefined, today: string, account: AccountKey): Partial<Draft> {
  try {
    const d = JSON.parse(readSessionSetting(draftKey(id)) ?? 'null') as Partial<Draft> | null;
    if (!d || (d.owner && d.owner !== 'guest' && d.owner !== account)) return {};
    if (d.date && d.date < today) return { ...d, month: undefined, date: '', time: '' };
    return d;
  } catch {
    return {};
  }
}

// 병원 목록의 "예약하기": 달력에서 날짜 → 그날 예약 가능한 시간 → 예약 신청
// 신청하면 그 병원 상담에 예약 요청(확인 대기)으로 남고, 확정은 병원이 한다
// 계정이 바뀌면(이 화면에서 로그아웃 등) 폼을 새로 그림 — 앞 계정이 고른 값이 다음 계정 이름으로 저장되지 않게
export function ReservePage() {
  const { account } = useAuth();
  return <ReserveForm key={account} />;
}

function ReserveForm() {
  const { t, i18n } = useTranslation();
  const { id } = useParams();
  const state = useHospitals();
  const nameOf = useHospitalName();
  const consult = useConsultThreads();
  const today = todayKst();
  const nowTime = nowKstTime();
  const { account, token } = useAuth();
  const [draft] = useState(() => readDraft(id, today, account));
  const [month, setMonth] = useState(draft.month ?? today.slice(0, 7)); // YYYY-MM
  const [date, setDate] = useState(draft.date ?? '');
  const [time, setTime] = useState(draft.time ?? '');
  // 진료과·상담 언어는 환자가 직접 고름 (전에는 병원 첫 진료과·화면 언어로 그냥 보냄 → 한국어 화면이면 상담 언어 ko, 11/26)
  const [dept, setDept] = useState<DepartmentKey | ''>(draft.dept ?? '');
  const [treatment, setTreatment] = useState(draft.treatment ?? ''); // 관심 진료항목 (선택, 11/30)
  const [language, setLanguage] = useState(draft.language ?? '');
  const [done, setDone] = useState(false);
  const [consent, setConsent] = useState<ConsentState>(() => ({ ...emptyConsent(), nationality: draft.nationality ?? '' }));
  const residency = useAuth().user?.residency;
  const checkResidency = useResidencyCheck();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const locale = i18n.language;
  const lastDay = addDays(today, DAYS_AHEAD - 1);
  const h = state.status === 'ready' ? state.data.items.find((x) => x.id === id) : undefined;

  // 비자 서류 도움(필수 선택)·상담 내용(선택) — 12/1, 챗봇 요청서와 같은 칸 (BookingCreate visa_needed·message)
  const [visa, setVisa] = useState<'' | 'yes' | 'no'>(draft.visa ?? '');
  const [note, setNote] = useState(''); // 건강정보가 들어갈 수 있어 탭 저장소에도 저장하지 않음

  // 화면 따라가기 · human in the loop (12/1, features/chatbot/replay.ts): 챗봇 카드의 값(사용자가 말한 것만)을 차례로 채우고 멈춤.
  // 채우는 동안만 잠그고, 끝나면 환자가 빈칸(보라색)·AI가 채운 값을 확인·수정하고 동의 → 이 화면에서 보내기 (보내기는 한 곳)
  const replay = useReplay();
  const screen = `reserve:${id}`;
  const ai = !!replay && replay.hospital === id;
  const aiPlaying = ai && replay.status === 'playing';
  const aiStep = ai ? currentStep(replay) : null;
  const aiPatch = ai ? appliedPatches(replay, screen) : {};
  // 환자가 채울 빈칸: 채우면 바로 표시가 사라짐
  const filledNow: Record<Target, boolean> = { date: !!date, time: !!time, dept: !!dept, language: !!language,
    nationality: !!consent.nationality, visa: !!visa, note: !!note.trim() };
  // 챗봇이 준 날짜·시간이 이 화면에서 고를 수 없는 값이면(휴진일·지난 날·찬 시간) 채우지 않고 환자가 고를 빈칸으로 (12/2 코드 검증)
  const aiDateOk = !!h && !!aiPatch.date && isBookable(h, aiPatch.date, today, nowTime);
  const aiTimeOk = aiDateOk && !!aiPatch.time && slotsFor(h!, aiPatch.date!, today, nowTime).some((s) => s.time === aiPatch.time && s.free);
  const aiSkipped: Target[] = [...(aiPatch.date && !aiDateOk ? ['date' as const] : []), ...(aiPatch.time && !aiTimeOk ? ['time' as const] : [])];
  const aiMissing = ai && replay.status === 'waiting' ? [...new Set([...replay.missing, ...aiSkipped])].filter((m) => !filledNow[m]) : [];
  useEffect(() => {
    if (!h) return;
    markReady(screen);
    return () => unmarkReady(screen);
  }, [h, screen]);
  useEffect(() => {
    if (!ai) return;
    if (aiPatch.date && aiDateOk) { setDate(aiPatch.date); setMonth(aiPatch.date.slice(0, 7)); }
    if (aiPatch.time && aiTimeOk) setTime(aiPatch.time);
    if (aiPatch.dept) setDept(aiPatch.dept as DepartmentKey);
    if (aiPatch.language) setLanguage(aiPatch.language);
    if (aiPatch.nationality) setConsent((c) => ({ ...c, nationality: aiPatch.nationality! }));
    if (aiPatch.visa === 'yes' || aiPatch.visa === 'no') setVisa(aiPatch.visa);
    if (aiPatch.note) setNote(aiPatch.note);
  }, [ai, replay?.index]); // eslint-disable-line react-hooks/exhaustive-deps -- index가 바뀔 때만
  // 지금 채우는 칸 · 다 채운 뒤 첫 빈칸을 화면 위쪽으로 (모바일은 아래 시트가 화면 아래를 가림 — styles.css scroll-margin)
  useEffect(() => {
    if (!aiStep || aiStep === 'hospital') return;
    const raf = requestAnimationFrame(() =>
      document.querySelector('.reserve-page .is-ai-now, .reserve-page .is-ai-missing')?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
    return () => cancelAnimationFrame(raf);
  }, [aiStep]);
  // 채운 칸이 모두 환자가 채팅에서 고른 값이면 "AI가 채웠어요" 대신 "고르신 내용으로 채웠어요"
  const aiAllPicked = ai && Object.keys(aiPatch).length > 0 && (Object.keys(aiPatch) as Target[]).every((x) => replay.picked.includes(x));
  const aiCls = (t: Target, base?: string) => [base, ai && aiPatch[t] && !aiSkipped.includes(t) && !replay.picked.includes(t) && 'ai-filled', aiStep === t && 'is-ai-now',
    aiMissing.includes(t) && 'is-ai-missing'].filter(Boolean).join(' ') || undefined;

  // 다시 채운 날짜·시간이 지금은 예약 안 되면 비움 (병원 정보를 받은 뒤 한 번)
  useEffect(() => {
    if (!h || !date) return;
    if (!isBookable(h, date, today, nowTime)) { setDate(''); setTime(''); return; }
    if (time && !slotsFor(h, date, today, nowTime).some((s) => s.time === time && s.free)) setTime('');
  }, [h]); // 병원 정보가 처음 들어올 때만 (고르는 중에는 화면이 이미 막음)

  useEffect(() => {
    if (done) return;
    writeSessionSetting(draftKey(id), JSON.stringify({ month, date, time, dept, treatment, language, nationality: consent.nationality,
      visa, owner: account } satisfies Draft));
  }, [id, done, month, date, time, dept, treatment, language, consent.nationality, visa, account]);

  // 달력 칸: 월요일 시작, 앞쪽 빈칸 포함
  const cells = useMemo(() => {
    const first = `${month}-01`;
    const lead = (new Date(`${first}T00:00:00Z`).getUTCDay() + 6) % 7;
    const days = new Date(Date.UTC(Number(month.slice(0, 4)), Number(month.slice(5, 7)), 0)).getUTCDate();
    return [...Array(lead).fill(''), ...Array.from({ length: days }, (_, i) => addDays(first, i))] as string[];
  }, [month]);

  if (state.status === 'loading') return <p className="list-status">{t('map.loading')}</p>;
  if (state.status === 'error') return <p className="list-status">{t('map.error')}</p>;
  if (!h) {
    return (
      <section className="placeholder-page">
        <p>{t('hospital.notFound')}</p>
        <Link to="/hospitals">← {t('reserve.back')}</Link>
      </section>
    );
  }
  if (!h.demo) {
    return (
      <section className="placeholder-page">
        <p>{t('hospital.notJoined')}</p>
        {h.tel && <p><a href={`tel:${h.tel}`}>{t('hospital.callBtn')} · {h.tel}</a></p>}
        <Link to="/hospitals">← {t('reserve.back')}</Link>
      </section>
    );
  }

  const slots = date ? slotsFor(h, date, today, nowTime) : [];
  const weekdays = Array.from({ length: 7 }, (_, i) =>
    new Intl.DateTimeFormat(locale, { weekday: 'short', timeZone: 'UTC' }).format(new Date(Date.UTC(2024, 0, 1 + i))),
  );
  const monthTitle = new Intl.DateTimeFormat(locale, { year: 'numeric', month: 'long', timeZone: 'UTC' }).format(new Date(`${month}-01T00:00:00Z`));
  const dateLabel = (d: string) =>
    new Intl.DateTimeFormat(locale, { month: 'long', day: 'numeric', weekday: 'short', timeZone: 'UTC' }).format(new Date(`${d}T00:00:00Z`));
  const shiftMonth = (n: number) => {
    const d = new Date(`${month}-01T00:00:00Z`);
    d.setUTCMonth(d.getUTCMonth() + n);
    setMonth(d.toISOString().slice(0, 7));
  };

  const pickDate = (d: string) => {
    if (aiPlaying) return;
    setDate(d);
    setTime('');
  };

  const member = consult.mode === 'member';
  const deptValue = dept || (h.depts.length === 1 ? h.depts[0] : ''); // 진료과가 하나뿐이면 그것
  // 관심 진료항목: 고른 진료과의 목록 (목록 없는 진료과면 칸 숨김). 진료과를 바꿔 목록에 없으면 '선택 안 함'
  const menu = deptValue ? treatmentsFor([deptValue]) : [];
  const treatmentValue = menu.includes(treatment) ? treatment : '';
  const pickTreatment = (v: string) => {
    setTreatment(v);
    if (v) recordEvent(h.id, 'interest', v, i18n.language); // 대시보드 "진료항목별 관심 → 상담"
  };
  // 예약 버튼: 진료과·상담 언어를 고르고, 회원이면 국적·단기 방문·전달 동의까지 해야 눌림
  // 상담 내용을 적고 한국어가 아닌 상담이면 번역(해외 AI) 동의도 (상담 폼 BookingForm과 같은 규칙)
  const needsTranslation = !!note.trim() && language !== 'ko';
  const canSubmit = !!date && !!time && !!deptValue && !!language && !!visa
    && (!member || (residency !== 'resident' && consentReady(consent, needsTranslation, residency)));
  const submit = async () => {
    if (!canSubmit) return;
    if (member && residency === 'resident') return setError(t('residency.err.notEligible'));
    if (member && !consentReady(consent, needsTranslation, residency)) return setError(t('booking.err.consentNeeded'));
    setError('');
    setBusy(true);
    try {
      if (member) await checkResidency(consent);
      await consult.requestBookingFor(
        { hospitalId: h.id, name: hospitalNames(h), dept: deptValue, district: h.district, photo: h.photo },
        { date, time, language, note: note.trim() || undefined },
        member ? { ...toExtra(consent, needsTranslation), treatment: treatmentValue || undefined, visaNeeded: visa === 'yes' } : undefined,
      );
      writeSessionSetting(draftKey(id), null);
      setDone(true);
      if (ai) {
        // 챗봇에서 넘어와 보낸 예약: 챗봇 대화에도 "신청 완료 · 확정되면 알림" 한 줄 (AI를 부르지 않는 고정 문구, 12/2)
        void noteBookingSent(account, token, i18n.language, t('replay.sentNote', { hospital: nameOf(h), when: `${dateLabel(date)} ${time}` }), t('reserve.toBookings'));
        stopReplay();
      }
    } catch (err) {
      setError(t(bookingErrorKey(err)));
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    return (
      <section className="reserve-page">
        <div className="reserve-done">
          <span className="reserve-done-mark" aria-hidden>✓</span>
          <h1>{t('reserve.doneTitle')}</h1>
          <p className="reserve-done-name">{nameOf(h)}</p>
          <p className="reserve-done-when">{dateLabel(date)} {time}</p>
          <p className="reserve-note">{t('reserve.doneBody')}</p>
          {/* 병원 답이 오면 사이트를 닫아도 알림 (아직 안 켠 기기만) */}
          <PushToggle variant="card" onlyWhenOff />
          <div className="reserve-done-actions">
            <Link to="/mypage/bookings" className="is-primary">{t('reserve.toBookings')}</Link>
            <Link to={`/booking?hospital=${encodeURIComponent(h.id)}`}>{t('reserve.toConsult')}</Link>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section className="reserve-page">
      <Link to="/hospitals" className="back-link">← {t('reserve.back')}</Link>
      <header className="reserve-head">
        <p className="hospital-type">{t('reserve.title')}</p>
        <h1>{nameOf(h)}</h1>
      </header>
      {IS_PUBLIC_DEPLOY && (
        // 공개 배포(Vercel 등)에서만: 예시 예약 시간이 실제 예약처럼 보이지 않게 (로컬 시연은 표시 안 함)
        <p className="reserve-example-notice" role="note">{t('reserve.exampleNotice')}</p>
      )}
      {member && residency === 'resident' && (
        // 국내 거주로 답한 계정은 날짜를 고르기 전에 먼저 알림 (결정 28)
        <p className="residency-blocked" role="alert">
          {t('residency.bookingBlocked')} <Link to="/mypage">{t('residency.editLink')}</Link>
        </p>
      )}

      {ai && (
        <div className="reserve-ai-note" role="status">
          <span className="ai-badge">{t('replay.agent')}</span>
          <p>
            {t(aiPlaying ? 'replay.reservePlaying' : aiMissing.length ? 'replay.reserveMissing' : aiAllPicked ? 'replay.reservePicked' : 'replay.reserveWaiting')}
            {aiMissing.length > 0 && <strong> {aiMissing.map((m) => t(`replay.step.${m}`)).join(' · ')}</strong>}
          </p>
          <button type="button" onClick={stopReplay}>{t(aiPlaying ? 'replay.manual' : 'replay.clearAi')}</button>
        </div>
      )}

      <div className={aiPlaying ? 'reserve-grid is-ai' : 'reserve-grid'}>
        <div className={aiCls('date', 'reserve-card')}>
          <h2>{t('reserve.pickDate')}</h2>
          <div className="reserve-month">
            <button type="button" onClick={() => shiftMonth(-1)} disabled={month <= today.slice(0, 7)} aria-label={t('reserve.prevMonth')}>‹</button>
            <strong>{monthTitle}</strong>
            <button type="button" onClick={() => shiftMonth(1)} disabled={month >= lastDay.slice(0, 7)} aria-label={t('reserve.nextMonth')}>›</button>
          </div>
          <div className="reserve-cal" role="grid">
            {weekdays.map((w) => <span key={w} className="reserve-wd">{w}</span>)}
            {cells.map((d, i) => {
              if (!d) return <span key={`e${i}`} />;
              const ok = isBookable(h, d, today, nowTime);
              const cls = ['reserve-day', ok && 'is-open', d === date && 'is-selected', d === today && 'is-today',
                d === date && ai && aiPatch.date && !replay.picked.includes('date') && 'ai-filled'].filter(Boolean).join(' ');
              return (
                <button key={d} type="button" className={cls} disabled={!ok} aria-pressed={d === date} onClick={() => pickDate(d)}>
                  {Number(d.slice(8))}
                </button>
              );
            })}
          </div>
          <p className="reserve-legend">
            <span className="dot is-open" /> {t('reserve.available')}
            <span className="dot" /> {t('reserve.unavailable')}
          </p>
        </div>

        <div className={aiMissing.includes('time') && date ? 'reserve-card is-ai-missing' : 'reserve-card'}>
          <h2>{t('reserve.pickTime')}</h2>
          {!date ? (
            <p className="reserve-empty">{t('reserve.dateFirst')}</p>
          ) : (
            <>
              <p className="reserve-selected">{dateLabel(date)}</p>
              <div className="reserve-times">
                {slots.map((s) => (
                  <button key={s.time} type="button" className={s.time === time ? aiCls('time', 'reserve-time is-selected') : 'reserve-time'}
                    disabled={!s.free} aria-pressed={s.time === time} onClick={() => !aiPlaying && setTime(s.time)}>
                    {s.time}
                  </button>
                ))}
              </div>
            </>
          )}
          {date && time && (
            <div className="reserve-confirm">
              <p className={aiCls('time')}><strong>{dateLabel(date)} {time}</strong></p>
              <div className="reserve-fields">
                <label className={aiCls('dept', 'auth-field')}>
                  <span>{t('reserve.dept')}</span>
                  <select value={deptValue} disabled={aiPlaying} onChange={(e) => setDept(e.target.value as DepartmentKey)}>
                    <option value="" disabled>{t('booking.choose')}</option>
                    {h.depts.map((d) => <option key={d} value={d}>{t(`dept.${d}`)}</option>)}
                  </select>
                </label>
                {menu.length > 0 && (
                  <label className="auth-field">
                    <span>{t('booking.treatment')}</span>
                    <select value={treatmentValue} onChange={(e) => pickTreatment(e.target.value)}>
                      <option value="">{t('booking.treatmentNone')}</option>
                      {menu.map((c) => <option key={c} value={c}>{t(`treatment.${c}`)}</option>)}
                    </select>
                  </label>
                )}
                <label className={aiCls('language', 'auth-field')}>
                  <span>{t('reserve.language')}</span>
                  <select value={language} disabled={aiPlaying} onChange={(e) => setLanguage(e.target.value)}>
                    <option value="" disabled>{t('booking.choose')}</option>
                    {LANGUAGES.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
                  </select>
                </label>
                <label className={aiCls('visa', 'auth-field')}>
                  <span>{t('reserve.visa')}</span>
                  <select value={visa} disabled={aiPlaying} onChange={(e) => setVisa(e.target.value as 'yes' | 'no')}>
                    <option value="" disabled>{t('booking.choose')}</option>
                    <option value="no">{t('reserve.visaNo')}</option>
                    <option value="yes">{t('reserve.visaYes')}</option>
                  </select>
                </label>
                <label className={aiCls('note', 'auth-field reserve-note-field')}>
                  <span>{t('consult.form.note')}</span>
                  <textarea rows={2} maxLength={300} value={note} readOnly={aiPlaying} placeholder={t('consult.form.notePlaceholder')}
                    onChange={(e) => setNote(e.target.value)} />
                </label>
              </div>
              {member && (
                // 국적은 동의 칸 묶음 안에 있음 → 묶음에 AI 표시·빈칸 표시. 동의 체크는 언제나 환자가 직접 (AI는 채우지 않음)
                <div className={[aiCls('nationality', 'reserve-consents'), ai && replay.status === 'waiting' && 'is-ai-you'].filter(Boolean).join(' ')}>
                  <BookingConsentFields value={consent} onChange={setConsent} hasNote={needsTranslation} />
                </div>
              )}
              {error && <p className="consult-form-error" role="alert">{error}</p>}
              {aiPlaying ? (
                <p className="reserve-ai-consent">{t('replay.consentHere')}</p>
              ) : (
                <>
                  <button type="button" className="reserve-submit" onClick={submit} disabled={busy || !canSubmit}>
                    {busy ? t('auth.submitting') : t('reserve.submit')}
                  </button>
                  {!canSubmit && !busy && residency !== 'resident' && <p className="reserve-need">{t('reserve.needAll')}</p>}
                </>
              )}
            </div>
          )}
          <p className="reserve-note">{t('reserve.note')}</p>
        </div>
      </div>
    </section>
  );
}
