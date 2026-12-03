import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useLocalized } from '../../lib/common';
import { HospitalThumb } from './HospitalThumb';
import { bookingDateFull, shortDate } from './format';
import { displayStatus, type ConsultThread } from './types';

interface Props {
  threads: ConsultThread[];
  onSelect: (id: string) => void;
}

// 상담·예약 첫 화면: 병원별 상담 목록 (12/2 사용자 테스트 — 전에는 들어가자마자 가장 최근 대화가 열렸음)
// 병원 1곳 = 1줄. 가장 최근 예약의 날짜·상태와 마지막 글을 같이 보여 줌
export function ConsultList({ threads, onSelect }: Props) {
  const { t, i18n } = useTranslation();
  const text = useLocalized();

  return (
    <div className="consult-start consult-home">
      <h1 id="consult-title">{t('consult.listTitle')}</h1>
      <p>{t('consult.listHint')}</p>
      <ul className="consult-home-list">
        {threads.map((th) => {
          const last = th.messages[th.messages.length - 1];
          const booking = [...th.messages].reverse().find((m) => m.booking)?.booking;
          const status = booking ? displayStatus(booking) : null;
          return (
            <li key={th.hospitalId}>
              <button type="button" className="consult-home-item" onClick={() => onSelect(th.hospitalId)}>
                <HospitalThumb photo={th.photo} size="lg" />
                <span className="consult-home-text">
                  <span className="consult-home-row">
                    <strong>{text(th.name)}</strong>
                    {th.unread > 0 && (
                      <span className="consult-badge" aria-label={t('consult.unread', { count: th.unread })}>
                        {th.unread}
                      </span>
                    )}
                  </span>
                  <span className="consult-home-meta">
                    {t(`dept.${th.dept}`)} · {t(`district.${th.district}`)}
                  </span>
                  {booking && status ? (
                    <span className="consult-home-row">
                      <span className="consult-home-date">{bookingDateFull(booking.date, booking.time, i18n.language)}</span>
                      <span className={`consult-status is-${status}`}>{t(`consult.status.${status}`)}</span>
                    </span>
                  ) : (
                    <span className="consult-home-meta">
                      {last?.text ? text(last.text) : t('consult.newThread')}
                      {last && <> · {shortDate(last.at, i18n.language)}</>}
                    </span>
                  )}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
      <Link to="/hospitals" className="consult-button">
        {t('consult.findHospital')}
      </Link>
    </div>
  );
}
