// 예약 폼 카드 안의 선택지 (12/2): 요청서에 빈칸이 있을 때, 예약 화면으로 보내기 전에 채팅 안에서 고르게 한다.
// - 빈칸(missing)만 보여 줌: 날짜·시간 · 진료과 · 상담 언어 · 국적 · 비자 서류 도움은 버튼, 상담 내용은 글(선택)
// - 다 고르면 [예약 화면에서 확인하고 보내기] → 고른 값 + AI가 들은 값을 예약 화면에 채움 (화면 따라가기, replay.ts).
//   AI를 다시 부르지 않음 (기다림 없음). 동의·보내기는 예약 화면에서 환자가 직접 (AI는 보내지 않음 — 결정 3·32)
// - 날짜·시간 후보는 예약 화면과 같은 규칙(features/reserve/availability.ts): 진료시간 안 30분 단위, 찬 시간 제외
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { LANGUAGES } from '../../i18n';
import { todayKst } from '../../lib/common';
import { nowKstTime } from '../consult/format';
import { COUNTRIES } from '../consult/BookingConsentFields';
import { addDays, DAYS_AHEAD, isBookable, slotsFor } from '../reserve/availability';
import { useHospitals } from '../hospital/useHospitals';
import { startReplay, useReplay, type FormData, type Target } from './replay';

const DATE_CHOICES = 7; // 가장 가까운 예약 가능한 날 몇 개를 보여 줄지

// 선택 버튼 한 줄. 컴포넌트 밖에 둔다 — 안에 두면 고를 때마다 새 컴포넌트로 취급돼 버튼이 통째로 다시 만들어짐 (포커스가 풀림)
function Chips({ value, onPick, options }: { value: string; onPick: (v: string) => void; options: [string, string][] }) {
  return (
    <div className="chat-choice-row">
      {options.map(([v, label]) => (
        <button key={v} type="button" className={v === value ? 'chat-choice is-on' : 'chat-choice'} aria-pressed={v === value} onClick={() => onPick(v)}>
          {label}
        </button>
      ))}
    </div>
  );
}

export function BookingChoices({ data, webId }: { data: FormData; webId: string }) {
  const { t, i18n } = useTranslation();
  const hs = useHospitals();
  const h = hs.status === 'ready' ? hs.data.items.find((x) => x.id === webId) : undefined;
  const replay = useReplay();
  const need = (k: string) => data.missing.includes(k);
  const k = data.known;

  const [date, setDate] = useState('');
  const [time, setTime] = useState('');
  const [dept, setDept] = useState('');
  const [language, setLanguage] = useState('');
  const [nationality, setNationality] = useState('');
  const [visa, setVisa] = useState<'' | 'yes' | 'no'>('');
  const [note, setNote] = useState('');

  const today = todayKst();
  const nowTime = nowKstTime();
  const dates = useMemo(() => {
    if (!h) return [];
    const out: string[] = [];
    for (let i = 0; i < DAYS_AHEAD && out.length < DATE_CHOICES; i++) {
      const d = addDays(today, i);
      if (isBookable(h, d, today, nowTime)) out.push(d);
    }
    return out;
  }, [h, today]); // eslint-disable-line react-hooks/exhaustive-deps -- 시각은 처음 값으로
  const times = h && date ? slotsFor(h, date, today, nowTime).filter((s) => s.free).map((s) => s.time) : [];
  const dateLabel = (d: string) =>
    new Intl.DateTimeFormat(i18n.language, { month: 'numeric', day: 'numeric', weekday: 'short', timeZone: 'UTC' }).format(new Date(`${d}T00:00:00Z`));
  let names: Intl.DisplayNames | null = null;
  try {
    names = new Intl.DisplayNames([i18n.language], { type: 'region' });
  } catch {
    names = null;
  }

  if (!h) return null;
  const ready = (!need('preferred_slots') || (!!date && !!time)) && (!need('department') || !!dept)
    && (!need('language') || !!language) && (!need('nationality') || !!nationality) && (!need('visa_needed') || !!visa);
  const playing = replay?.status === 'playing';

  // 고른 값 + AI가 들은 값 → 빈칸 없는 예약 폼으로 예약 화면을 채움
  const go = () => {
    if (!ready || playing) return;
    // 환자가 여기서 직접 고른 칸 → 예약 화면에서 'AI가 채움' 표시를 붙이지 않음
    const picked: Target[] = [
      ...(need('preferred_slots') ? (['date', 'time'] as const) : []), ...(need('department') ? (['dept'] as const) : []),
      ...(need('language') ? (['language'] as const) : []), ...(need('nationality') ? (['nationality'] as const) : []),
      ...(need('visa_needed') ? (['visa'] as const) : []), ...(need('inquiry') && note.trim() ? (['note'] as const) : []),
    ];
    void startReplay({
      type: 'booking_form',
      data: {
        ...data,
        missing: [],
        known: {
          ...k,
          ...(need('preferred_slots') ? { preferred_slots: [`${date} ${time}`] } : {}),
          ...(need('department') ? { department_code: dept } : {}),
          ...(need('language') ? { language } : {}),
          ...(need('nationality') ? { nationality } : {}),
          ...(need('visa_needed') ? { visa_needed: visa === 'yes' } : {}),
          ...(need('inquiry') && note.trim() ? { inquiry: note.trim() } : {}),
        },
      },
    }, webId, picked);
  };

  return (
    <div className="chat-choices">
      <p className="chat-choices-title">{t('replay.pick.title')}</p>
      {need('preferred_slots') && (
        <>
          <p className="chat-choice-label">{t('replay.step.date')}</p>
          <Chips value={date} onPick={(v) => { setDate(v); setTime(''); }} options={dates.map((d) => [d, dateLabel(d)])} />
          {date && (
            <>
              <p className="chat-choice-label">{t('replay.step.time')}</p>
              {times.length ? <Chips value={time} onPick={setTime} options={times.map((x) => [x, x])} /> : <p className="chat-card-note">{t('replay.pick.noTimes')}</p>}
            </>
          )}
        </>
      )}
      {need('department') && (
        <>
          <p className="chat-choice-label">{t('replay.step.dept')}</p>
          <Chips value={dept} onPick={setDept} options={h.depts.map((d) => [d, t(`dept.${d}`)])} />
        </>
      )}
      {need('language') && (
        <>
          <p className="chat-choice-label">{t('replay.step.language')}</p>
          <Chips value={language} onPick={setLanguage} options={LANGUAGES.map((l) => [l.code, l.label])} />
        </>
      )}
      {need('nationality') && (
        <>
          <p className="chat-choice-label">{t('replay.step.nationality')}</p>
          <Chips value={nationality} onPick={setNationality} options={COUNTRIES.map((c) => [c, names?.of(c) ?? c])} />
        </>
      )}
      {need('visa_needed') && (
        <>
          <p className="chat-choice-label">{t('reserve.visa')}</p>
          <Chips value={visa} onPick={(v) => setVisa(v as 'yes' | 'no')} options={[['no', t('reserve.visaNo')], ['yes', t('reserve.visaYes')]]} />
        </>
      )}
      {need('inquiry') && (
        <label className="chat-choice-note">
          <span className="chat-choice-label">{t('replay.pick.note')}</span>
          <textarea rows={2} maxLength={300} value={note} placeholder={t('consult.form.notePlaceholder')} onChange={(e) => setNote(e.target.value)} />
        </label>
      )}
      <button type="button" className="chat-choices-go" disabled={!ready || playing} onClick={go}>
        {t(playing ? 'replay.playing' : 'replay.pick.go')}
      </button>
      <p className="chat-card-note">{t(ready ? 'replay.sendOnPage' : 'replay.pick.need')}</p>
    </div>
  );
}
