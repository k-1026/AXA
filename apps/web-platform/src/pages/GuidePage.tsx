import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { LegalLinks } from '../features/legal/LegalLinks';
import { GuideDemo, type GuideKey } from '../features/guide/GuideDemo';

// 가이드북: 외국인 환자를 위한 메디대구 이용 방법 (로그인 없이 누구나, 2026-11-26)
// 구성 (2026-11-30 개편): 큰 제목 + 시작 버튼 → 01~08 단계 버튼 → 고른 단계 하나를 크게 (움짤 + 짧은 설명 + 이전/다음)
//   → 마지막 시작 버튼. 주소 끝 #guide-<단계>로 바로 열 수 있음 (예: /guide#guide-booking)
// 내용은 실제 기능·규칙 기준 — 예약 규칙은 docs/booking-rules.md, 체류 형태는 결정 28. 기능이 바뀌면 문구(guide.s.*)도 같이 고치기
const SECTIONS: { key: GuideKey; to: string }[] = [
  { key: 'about', to: '/hospitals' },
  { key: 'start', to: '/login' },
  { key: 'find', to: '/hospitals' },
  { key: 'chatbot', to: '/chatbot' },
  { key: 'booking', to: '/booking' },
  { key: 'before', to: '/mypage/bookings' },
  { key: 'after', to: '/aftercare' },
  { key: 'safety', to: '/legal/medical-law' },
];

const num = (i: number) => String(i + 1).padStart(2, '0');

function indexFromHash(): number {
  const key = window.location.hash.replace('#guide-', '');
  const i = SECTIONS.findIndex((s) => s.key === key);
  return i < 0 ? 0 : i;
}

export function GuidePage() {
  const { t } = useTranslation();
  const [active, setActive] = useState(indexFromHash);
  const panelRef = useRef<HTMLElement>(null);

  // 뒤로가기·링크로 주소의 #이 바뀌면 그 단계로
  useEffect(() => {
    const onHash = () => setActive(indexFromHash());
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  const select = (i: number, scroll = false) => {
    setActive(i);
    window.history.replaceState(null, '', `#guide-${SECTIONS[i].key}`);
    // 좁은 화면에서는 단계 버튼 아래로 패널이 밀려나니 패널이 보이게
    if (scroll) panelRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  };

  const s = SECTIONS[active];
  const items = t(`guide.s.${s.key}.items`, { returnObjects: true }) as string[];

  const ctas = (
    <div className="guide-ctas">
      <Link to="/hospitals" className="guide-cta">
        {t('guide.cta')} →
      </Link>
      <Link to="/chatbot" className="guide-cta is-secondary">
        {t('guide.cta2')} →
      </Link>
    </div>
  );

  return (
    <div className="mypage guide-page">
      <nav className="mp-breadcrumb" aria-label="breadcrumb">
        <Link to="/">{t('mypage.home')}</Link>
        <span aria-hidden="true">/</span>
        <span aria-current="page" className="is-current">
          {t('nav.guide')}
        </span>
      </nav>

      <header className="guide-hero">
        <p className="guide-eyebrow">{t('guide.eyebrow')}</p>
        <h1>{t('guide.title')}</h1>
        <p className="guide-hero-sub">{t('guide.subtitle')}</p>
        {ctas}
      </header>

      {/* 단계 버튼: 누르면 아래에 그 단계가 크게 */}
      <div className="guide-tabs" role="tablist" aria-label={t('guide.toc')}>
        {SECTIONS.map((sec, i) => (
          <button
            key={sec.key}
            type="button"
            role="tab"
            id={`guide-tab-${sec.key}`}
            aria-selected={i === active}
            aria-controls="guide-panel"
            className={`guide-tab ${i === active ? 'is-active' : ''} ${sec.key === 'safety' ? 'is-safety' : ''}`}
            onClick={() => select(i, true)}
          >
            <span className="guide-num">{num(i)}</span>
            <span className="guide-tab-title">{t(`guide.s.${sec.key}.title`)}</span>
          </button>
        ))}
      </div>

      <section
        ref={panelRef}
        id="guide-panel"
        role="tabpanel"
        aria-labelledby={`guide-tab-${s.key}`}
        className={`mp-card guide-panel ${s.key === 'safety' ? 'is-safety' : ''}`}
      >
        {/* key로 단계가 바뀔 때마다 움짤을 처음부터 */}
        <GuideDemo key={s.key} kind={s.key} />
        <div className="guide-panel-body">
          <p className="guide-eyebrow">
            <span className="guide-step-no">{num(active)}</span> {t(`guide.s.${s.key}.eyebrow`)}
          </p>
          <h2>{t(`guide.s.${s.key}.title`)}</h2>
          <ul>
            {(Array.isArray(items) ? items : []).map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
          <Link to={s.to} className="guide-link">
            {t(`guide.s.${s.key}.link`)} →
          </Link>
          <div className="guide-pager">
            <button type="button" onClick={() => select(active - 1)} disabled={active === 0}>
              ← {t('guide.prev')}
            </button>
            <span aria-hidden="true">
              {active + 1} / {SECTIONS.length}
            </span>
            <button type="button" onClick={() => select(active + 1)} disabled={active === SECTIONS.length - 1}>
              {t('guide.next')} →
            </button>
          </div>
        </div>
      </section>

      {/* 마지막에 다시 시작 버튼 */}
      <section className="guide-close">
        <h2>{t('guide.closeTitle')}</h2>
        {ctas}
      </section>

      <p className="guide-footnote">{t('guide.footnote')}</p>
      <LegalLinks />
    </div>
  );
}
