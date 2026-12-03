import { useEffect } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { CircleMarker, MapContainer, TileLayer } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import { TILE_ATTRIBUTION, TILE_URL, TILE_OPTIONS } from '../features/map/tiles';
import { DEPARTMENT_COLORS } from '../features/hospital/filters';
import { HospitalPhoto } from '../features/hospital/HospitalPhoto';
import { instagramHandle, useHospitalName } from '../features/hospital/name';
import { useHospitals } from '../features/hospital/useHospitals';
import type { Hospital } from '../features/hospital/types';
import { HospitalAddress } from '../features/hospital/HospitalAddress';
import { languageSupportOf, SUPPORT_LANGS } from '../features/hospital/languageSupport';
import { useIsResident } from '../components/auth';
import { recordEvent, recordPageView } from '../features/hospital/pageView';

const DAY_KEYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'] as const;

export function HospitalDetailPage() {
  const { t, i18n } = useTranslation();
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const state = useHospitals();
  const nameOf = useHospitalName();
  const resident = useIsResident();

  // 병원 대시보드 "상세페이지 방문자" (하루 한 번, 개인정보 없음 — features/hospital/pageView.ts)
  const found = state.status === 'ready' && state.data.items.some((x) => x.id === id);
  useEffect(() => {
    if (found && id) recordPageView(id, i18n.language);
  }, [found, id]); // 언어를 바꿔도 다시 보내지 않음

  if (state.status === 'loading') return <p className="list-status">{t('map.loading')}</p>;
  if (state.status === 'error') return <p className="list-status">{t('map.error')}</p>;

  const h = state.data.items.find((x) => x.id === id);
  // 상세 버튼 기록 (11/30 B·C 묶음) → 대시보드 "상세페이지에서 누른 버튼"
  const click = (target: string) => () => { if (h) recordEvent(h.id, 'click', target, i18n.language); };
  if (!h) {
    return (
      <section className="placeholder-page">
        <p>{t('hospital.notFound')}</p>
        <Link to="/hospitals">← {t('hospital.back')}</Link>
      </section>
    );
  }

  return (
    <article className="hospital-detail">
      {/* 목록에서 왔으면 뒤로 가기 (필터 유지), 주소로 바로 들어왔으면 목록으로 */}
      <Link
        to="/hospitals"
        className="back-link"
        onClick={(e) => {
          if (location.state?.fromList) {
            e.preventDefault();
            navigate(-1);
          }
        }}
      >
        ← {t('hospital.back')}
      </Link>

      <header className="detail-head">
        <HospitalPhoto src={h.photo} className="detail-photo" />
        <div>
          <p className="hospital-type">{t(`hospitalType.${h.type}`, { defaultValue: h.type })}</p>
          <h1>{nameOf(h)}</h1>
          <ul className="dept-tags">
            {h.depts.map((d) => (
              <li key={d}>{t(`dept.${d}`)}</li>
            ))}
          </ul>
          {/* 사후관리 지원 병원: 방문 완료 뒤 사후관리에서 이 병원 의료진과 대화 */}
          {h.aftercare && (
            <p className="detail-aftercare">
              <span className="popup-badge is-aftercare">{t('popup.aftercare')}</span>
              {t('hospital.aftercareNote')}
            </p>
          )}
          {resident ? (
            <p className="residency-blocked">
              {t('residency.eligibilityNote')} <Link to="/mypage">{t('residency.editLink')}</Link>
            </p>
          ) : h.demo ? (
            // 목록 카드와 같은 두 버튼: 예약하기(달력 → 시간 → 신청) · 병원에 상담하기 (2026-11-26). 입점(가상) 병원만
            <div className="detail-actions">
              <Link to={`/reserve/${encodeURIComponent(h.id)}`} className="detail-consult" onClick={click('reserve')}>
                {t('hospital.reserveBtn')}
              </Link>
              <Link to={`/booking?hospital=${encodeURIComponent(h.id)}`} className="detail-consult is-secondary" onClick={click('consult')}>
                {t('consult.startWith')}
              </Link>
            </div>
          ) : (
            <>
              <p className="detail-consult-note">{t('hospital.notJoined')}</p>
              {/* 입점 안 한 병원은 여기서 할 수 있는 일이 없어 막다른 화면이었음 → 다음에 갈 곳을 위쪽에 (12/2 사용자 테스트) */}
              <p className="detail-next">
                <Link to="/prices">{t('next.prices')} →</Link>
                <Link to="/chatbot">{t('guide.cta2')} →</Link>
              </p>
            </>
          )}
          <dl className="hospital-facts">
            <dt>{t('popup.addr')}</dt>
            <dd><HospitalAddress addr={h.addr} /></dd>
            {h.tel && (
              <>
                <dt>{t('popup.tel')}</dt>
                <dd><a href={`tel:${h.tel}`} onClick={click('call')}>{h.tel}</a></dd>
              </>
            )}
            {h.url && (
              <>
                <dt>{t('hospital.homepage')}</dt>
                <dd>
                  <a href={h.url} target="_blank" rel="noopener noreferrer" onClick={click('homepage')}>
                    {h.url}
                  </a>
                </dd>
              </>
            )}
            {h.email && (
              <>
                <dt>{t('hospital.email')}</dt>
                <dd><a href={`mailto:${h.email}`} onClick={click('email')}>{h.email}</a></dd>
              </>
            )}
            {h.instagram && (
              <>
                <dt>{t('hospital.instagram')}</dt>
                <dd>
                  <a href={h.instagram} target="_blank" rel="noopener noreferrer" onClick={click('instagram')}>
                    {instagramHandle(h.instagram)}
                  </a>
                </dd>
              </>
            )}
          </dl>
        </div>
      </header>

      <div className="detail-grid">
        <section className="detail-card">
          <h2>{t('hospital.hours')}</h2>
          <HoursTable hospital={h} />
          <p className="detail-note">{t('hospital.hoursNote')}</p>
        </section>

        <section className="detail-card">
          <h2>{t('hospital.facilities')}</h2>
          <dl className="hospital-facts">
            <dt>{t('hospital.emergencyDay')}</dt>
            <dd>{yesNo(t, h.emergencyDay)}</dd>
            <dt>{t('hospital.emergencyNight')}</dt>
            <dd>{yesNo(t, h.emergencyNight)}</dd>
            <dt>{t('hospital.parking')}</dt>
            <dd>{h.parking !== undefined ? t('hospital.parkingSpaces', { count: h.parking }) : ''}</dd>
            <dt>{t('hospital.parkingFee')}</dt>
            <dd>{yesNo(t, h.parkingFee)}</dd>
            {h.parkingNote && (
              <>
                <dt>{t('hospital.parkingNote')}</dt>
                <dd>{h.parkingNote}</dd>
              </>
            )}
          </dl>
        </section>

        <LanguageCard hospitalId={h.id} />

        <section className="detail-card detail-map-card">
          <h2>{t('hospital.location')}</h2>
          <MapContainer center={[h.lat, h.lng]} zoom={16} className="detail-map">
            <TileLayer attribution={TILE_ATTRIBUTION} url={TILE_URL} {...TILE_OPTIONS} />
            <CircleMarker
              center={[h.lat, h.lng]}
              radius={9}
              pathOptions={{ color: '#ffffff', weight: 2, fillColor: DEPARTMENT_COLORS[h.depts[0]], fillOpacity: 1 }}
            />
          </MapContainer>
        </section>
      </div>

      <p className="detail-source">
        {t('popup.source', { date: state.data.meta.fetchedAt.slice(0, 10) })}
        {h.edited && <> · {t('hospital.edited')}</>}
      </p>
    </article>
  );
}

// 진료·상담 언어: 각 언어 자기 이름으로 (어느 화면 언어에서도 알아보게)
const LANG_NAME: Record<string, string> = {
  ko: '한국어', en: 'English', 'zh-CN': '中文(简体)', 'zh-TW': '中文(繁體)', ja: '日本語', vi: 'Tiếng Việt', ru: 'Русский', mn: 'Монгол', th: 'ไทย',
};

// 진료·상담 언어 — '직접 소통 가능'과 '통역 지원'을 나눠서. 정보 없으면 지원한다고 쓰지 않음
function LanguageCard({ hospitalId }: { hospitalId: string }) {
  const { t } = useTranslation();
  const s = languageSupportOf(hospitalId);
  // 필터에 있는 언어는 화면 언어로, 그 밖(병원이 입력한 간체·번체·몽골어·태국어)은 그 언어 이름 그대로
  const name = (l: string) => ((SUPPORT_LANGS as readonly string[]).includes(l) ? t(`filter.langs.${l}`) : LANG_NAME[l] ?? l);
  const names = (ls: string[]) => (ls.length ? ls.map(name).join(', ') : t('filter.langNoneShort'));
  return (
    <section className="detail-card">
      <h2>
        {t('filter.lang')}
        {s?.sample && <span className="detail-sample">{t('filter.sample')}</span>}
      </h2>
      {s ? (
        <dl className="hospital-facts">
          <dt>{t('filter.direct')}</dt>
          <dd>{names(s.direct)}</dd>
          <dt>{t('filter.interpret')}</dt>
          <dd>{names(s.interpret)}</dd>
        </dl>
      ) : (
        <p className="detail-note">{t('filter.langUnknown')}</p>
      )}
    </section>
  );
}

function yesNo(t: (k: string) => string, v: boolean | undefined) {
  if (v === undefined) return '';
  return v ? t('hospital.yes') : t('hospital.no');
}

function HoursTable({ hospital: h }: { hospital: Hospital }) {
  const { t } = useTranslation();
  // 요일별 시간이 없으면 일요일·공휴일 휴진 표시만 보여줌
  const closedText = (v?: string) => (v === 'closed' ? t('hospital.closed') : v ?? '');

  return (
    <table className="hours-table">
      <tbody>
        {DAY_KEYS.map((day, i) => {
          const slot = h.hours?.[i];
          let text = slot ? `${slot[0]} – ${slot[1]}` : '';
          if (!slot && day === 'sun') text = closedText(h.sunday);
          return (
            <tr key={day}>
              <th scope="row">{t(`day.${day}`)}</th>
              <td>{text}</td>
            </tr>
          );
        })}
        <tr>
          <th scope="row">{t('day.holiday')}</th>
          <td>{closedText(h.holiday)}</td>
        </tr>
        <tr>
          <th scope="row">{t('hospital.lunchWeek')}</th>
          <td>{h.lunchWeek ?? ''}</td>
        </tr>
        <tr>
          <th scope="row">{t('hospital.lunchSat')}</th>
          <td>{h.lunchSat ?? ''}</td>
        </tr>
        <tr>
          <th scope="row">{t('hospital.rcvWeek')}</th>
          <td>{h.rcvWeek ?? ''}</td>
        </tr>
        <tr>
          <th scope="row">{t('hospital.rcvSat')}</th>
          <td>{h.rcvSat ?? ''}</td>
        </tr>
      </tbody>
    </table>
  );
}
