import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { CalendarIcon, DaeguSkyline, PlusIcon } from './icons';
import { ScheduleEntry } from './ScheduleEntry';
import { KST, todayKst } from '../../lib/common';
import type { ScheduleItem } from './sampleData';
import { byDateTime, planToItem, useTripSchedule } from './tripSchedule';
import { useConsultThreads } from '../consult/useConsultThreads';
import { displayStatus } from '../consult/types';

interface Props {
  start: string;
  end: string;
  items: ScheduleItem[]; // 예시 일정 (데모 계정). 내가 넣은 일정·내 병원 예약은 이 카드가 읽어 합침
}

const MAX_TEXT = 60;
// 보기 (12/2): 기본은 오늘부터의 일정만. 지난 일정은 숨겨 두고 골라서 봄
const VIEWS = ['upcoming', 'past', 'all'] as const;
type View = (typeof VIEWS)[number];
// 시간은 목록에서 한 번 고르면 바로 닫히게 (브라우저 시간 입력창은 고른 뒤에도 열려 있음). 07:00~22:30, 30분 단위
const TIMES = Array.from({ length: 32 }, (_, i) => `${String(7 + Math.floor(i / 2)).padStart(2, '0')}:${i % 2 ? '30' : '00'}`);

// 여행 기간 표시: 언어별 날짜 형식 (예: 11월 20일 – 22일, Nov 20 – 22)
// formatRange는 ES2021 타입이라 tsconfig(ES2020)에 맞춰 타입만 보강
type RangeFormat = Intl.DateTimeFormat & { formatRange(a: Date, b: Date): string };

function formatRange(start: string, end: string, lang: string) {
  const fmt = new Intl.DateTimeFormat(lang, { month: 'long', day: 'numeric', timeZone: KST });
  return (fmt as RangeFormat).formatRange(new Date(`${start}T00:00:00+09:00`), new Date(`${end}T00:00:00+09:00`));
}

export function ScheduleCard({ start, end, items }: Props) {
  const { t, i18n } = useTranslation();
  const { plans, add, remove } = useTripSchedule();
  const [open, setOpen] = useState(false);
  const [view, setView] = useState<View>('upcoming');
  const [date, setDate] = useState(todayKst());
  const [time, setTime] = useState('');
  const [text, setText] = useState('');

  // 내 병원 예약 (12/2): 살아 있는 예약(확인 대기·시간 제안·확정) 중 아직 지나지 않은 것이 자동으로 일정에 뜸.
  // 취소·거절·방문 완료되면 빠짐. 예약 관리와 같은 목록(useConsultThreads)이라 병원이 확정하면 여기 표시도 바뀜
  const { bookings } = useConsultThreads();
  const today = todayKst();
  const booked: ScheduleItem[] = bookings.flatMap(({ thread, message, booking }) => {
    const s = displayStatus(booking);
    if ((s !== 'pending' && s !== 'proposed' && s !== 'confirmed') || booking.date < today) return [];
    return [{ id: `booking-${message.id}`, date: booking.date, time: booking.time, kind: 'hospital' as const, title: typeof thread.name === 'string' ? { ko: thread.name, en: thread.name } : thread.name, place: [], addedBy: 'user' as const, bookingStatus: s }];
  });

  const mine = new Set(plans.map((p) => p.id));
  const all = [...items, ...booked, ...plans.map(planToItem)].sort(byDateTime);
  const pastCount = all.filter((x) => x.date < today).length;
  const shown = view === 'all' ? all : all.filter((x) => (x.date < today) === (view === 'past'));
  // 여행 기간: 데모 예시 기간이 없으면 내 일정의 첫날~마지막 날
  const from = start || all[0]?.date;
  const to = end || all[all.length - 1]?.date;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!date || date < today || !text.trim()) return; // 지난 날짜는 등록 안 함
    add({ date, time, text: text.trim() });
    setText('');
    setTime('');
    setOpen(false);
    setView((v) => (v === 'past' ? 'upcoming' : v)); // 새 일정은 오늘 이후라 지난 일정 보기에서는 안 보임
  };

  return (
    <section className="mp-card mp-schedule" aria-labelledby="mp-schedule-title">
      <DaeguSkyline />
      <div className="mp-card-head">
        <h2 id="mp-schedule-title">{t('mypage.schedule.title')}</h2>
      </div>
      {from && to && (
        <p className="mp-trip-range">
          <CalendarIcon />
          {formatRange(from, to, i18n.language)}
        </p>
      )}
      {all.length > 0 && (
        <div className="mp-sched-filter" role="group" aria-label={t('mypage.schedule.filter.label')}>
          {VIEWS.map((v) => (
            <button key={v} type="button" className={view === v ? 'is-on' : undefined} aria-pressed={view === v} onClick={() => setView(v)}>
              {t(`mypage.schedule.filter.${v}`)}
              {v === 'past' && pastCount > 0 && ` ${pastCount}`}
            </button>
          ))}
        </div>
      )}
      {all.length > 0 && shown.length === 0 && <p className="mp-sched-empty">{t(`mypage.schedule.empty.${view === 'past' ? 'past' : 'upcoming'}`)}</p>}
      {shown.length > 0 && (
        // 일정이 많으면 이 안에서만 스크롤 (카드 높이는 그대로)
        <div className="mp-timeline-scroll">
          <ol className="mp-timeline">
            {shown.map((item) => (
              <ScheduleEntry key={item.id} item={item} onRemove={mine.has(item.id) ? () => remove(item.id) : undefined} />
            ))}
          </ol>
        </div>
      )}

      {open ? (
        <form className="mp-plan-form" onSubmit={submit}>
          <label>
            <span>{t('mypage.schedule.form.date')}</span>
            <input type="date" value={date} min={today} required onChange={(e) => setDate(e.target.value)} />
          </label>
          <label>
            <span>{t('mypage.schedule.form.time')}</span>
            <select value={time} onChange={(e) => setTime(e.target.value)}>
              <option value="">{t('mypage.schedule.form.noTime')}</option>
              {TIMES.map((x) => (
                <option key={x} value={x}>
                  {x}
                </option>
              ))}
            </select>
          </label>
          <label className="mp-plan-text">
            <span>{t('mypage.schedule.form.text')}</span>
            <input
              type="text"
              value={text}
              required
              maxLength={MAX_TEXT}
              placeholder={t('mypage.schedule.form.placeholder')}
              onChange={(e) => setText(e.target.value)}
            />
          </label>
          <div className="mp-plan-actions">
            <button type="button" className="mp-plan-cancel" onClick={() => setOpen(false)}>
              {t('mypage.schedule.form.cancel')}
            </button>
            <button type="submit" className="mp-plan-save" disabled={!date || date < today || !text.trim()}>
              {t('mypage.schedule.form.save')}
            </button>
          </div>
        </form>
      ) : (
        <button type="button" className="mp-text-link mp-add" onClick={() => setOpen(true)}>
          <PlusIcon />
          {t('mypage.schedule.add')}
        </button>
      )}
    </section>
  );
}
