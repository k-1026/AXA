import { Link } from 'react-router-dom';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { AdRotator, type Ad } from '../components/AdRotator';
import { DepartmentFilter } from '../features/map/DepartmentFilter';
import { HospitalMap } from '../features/map/HospitalMap';
import { HospitalSearch } from '../features/map/HospitalSearch';
import { useHospitals } from '../features/hospital/useHospitals';
import type { DepartmentKey, Hospital } from '../features/hospital/types';
import { onMap } from '../features/hospital/filters';
import { hasAftercare } from '../features/hospital/membership';

// 메인 하단 광고 배너 (비의료 일반 광고주만 · 5초마다 두 칸씩 넘어감)
const ADS: Ad[] = [
  // 두 칸짜리 배너 (wide: 한 화면에 이것만)
  { image: '/ads/daegu-festival-en.webp', alt: "Daegu Festival — Daegu, Let's Play! Explore Daegu festivals with Daekimi & Oejimong", wide: true },
  { image: '/ads/eworld-daegu.webp', alt: "E-World Daegu — Your Daegu play date. Let's play", href: 'https://eworld.kr/#' },
  { image: '/ads/daegu-chimac-festival.webp', alt: 'Daegu Chimac Festival — Chicken. Beer. Daegu. Taste the fun', href: 'https://www.chimacfestival.com' },
];

export function MainPage() {
  const { t } = useTranslation();
  const state = useHospitals();
  const [dept, setDept] = useState<DepartmentKey | null>(null);
  // 병원 이름 검색 결과. 있으면 그 병원만 지도에 표시하고 확대
  const [found, setFound] = useState<Hospital[] | null>(null);
  const [searchKey, setSearchKey] = useState(0);
  // 사후관리 가능한 병원만 보기 (지도 위 작은 체크)
  const [aftercareOnly, setAftercareOnly] = useState(false);

  const search = (result: Hospital[] | null) => {
    setFound(result);
    if (result) setDept(null);
  };

  // 진료과를 고르면 검색은 해제
  const selectDept = (d: DepartmentKey | null) => {
    setDept(d);
    if (found) {
      setFound(null);
      setSearchKey((k) => k + 1);
    }
  };

  // 지도에는 등록 병원 전부(기타 포함) + 시연용 예시 병원
  const mapItems = useMemo(() => (state.status === 'ready' ? state.data.items.filter(onMap) : []), [state]);

  const visible = useMemo(() => {
    if (state.status !== 'ready') return [];
    if (found) return found;
    const items = aftercareOnly ? mapItems.filter(hasAftercare) : mapItems;
    return dept ? items.filter((h) => h.depts.includes(dept)) : items;
  }, [mapItems, dept, found, aftercareOnly]);

  return (
    <div className="main-page">
      {/* 처음 온 사람에게 무엇을 하는 곳인지 + 다음 행동 3개 (2026-12-01 디자인 평가 · 12/2 가이드북 버튼 추가) */}
      <section className="home-intro">
        <p>{t('home.intro')}</p>
        {/* 좁은 화면은 짧은 이름으로 한 줄 (병원 · 챗봇 · 가이드북), 넓은 화면은 긴 이름 */}
        <div className="guide-ctas is-compact">
          <Link to="/hospitals" className="guide-cta" aria-label={t('guide.cta')}>
            <span className="cta-long">{t('guide.cta')} →</span>
            <span className="cta-short">{t('next.short.hospitals')}</span>
          </Link>
          <Link to="/chatbot" className="guide-cta is-secondary" aria-label={t('guide.cta2')}>
            <span className="cta-long">{t('guide.cta2')} →</span>
            <span className="cta-short">{t('next.short.chatbot')}</span>
          </Link>
          <Link to="/guide" className="guide-cta is-secondary" aria-label={t('guide.cta3')}>
            <span className="cta-long">{t('guide.cta3')} →</span>
            <span className="cta-short">{t('next.short.guide')}</span>
          </Link>
        </div>
      </section>
      <section className="map-card" aria-labelledby="map-title">
        <div className="map-card-head">
          <h1 id="map-title">{t('map.title')}</h1>
          {/* 개수는 제목 옆, 검색창은 오른쪽 끝 고정 (개수 글자 길이에 따라 검색창이 밀리지 않게) */}
          {state.status === 'ready' && (
            <span className="map-count">{t('map.count', { count: visible.length })}</span>
          )}
          {state.status === 'ready' && (
            <label className="map-toggle" title={t('map.aftercareHint')}>
              <input
                id="map-aftercare-only"
                type="checkbox"
                checked={aftercareOnly}
                onChange={(e) => {
                  setAftercareOnly(e.target.checked);
                  if (found) {
                    setFound(null);
                    setSearchKey((k) => k + 1);
                  }
                }}
              />
              <span>{t('map.aftercareOnly')}</span>
            </label>
          )}
          {state.status === 'ready' && (
            <HospitalSearch key={searchKey} hospitals={mapItems} onSearch={search} />
          )}
        </div>
        {/* 지도 왼쪽 · 진료과 선택 오른쪽 (태블릿 이하는 지도 아래) */}
        <div className="map-body">
          <div className="map-area">
            {state.status === 'loading' && <p className="map-status">{t('map.loading')}</p>}
            {state.status === 'error' && <p className="map-status">{t('map.error')}</p>}
            {state.status === 'ready' && (
              <HospitalMap hospitals={visible} fetchedAt={state.data.meta.fetchedAt} selectedDept={dept} focus={found} />
            )}
          </div>
          <DepartmentFilter selected={dept} onSelect={selectDept} />
        </div>
      </section>

      <AdRotator ads={ADS} />
    </div>
  );
}
