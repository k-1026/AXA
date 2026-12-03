import { Link, useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { LANGUAGES } from '../i18n';
import { CURRENCIES, useCurrency, type Currency } from '../components/currency';
import { useAuth } from '../components/auth';
import { NotificationBell } from '../features/notifications/NotificationBell';
import { useNotifications } from '../features/notifications/NotificationsProvider';
import { Logo } from '../components/Logo';

interface Props {
  navOpen: boolean;
  onToggleNav: () => void;
}

export function Header({ navOpen, onToggleNav }: Props) {
  const { t, i18n } = useTranslation();
  const { currency, setCurrency } = useCurrency();
  const { user, logout } = useAuth();
  const location = useLocation();
  const here = location.pathname;
  // 메뉴가 서랍 안에 숨으므로, 새 알림(상담·예약·사후관리)이 있으면 햄버거 버튼에 빨간 점
  const { countFor } = useNotifications();
  const unread = countFor('/booking') + countFor('/mypage/bookings') + countFor('/aftercare');

  return (
    <header className="site-header">
      <div className="brand-wrap">
        <Link to="/" className="brand" aria-label="MediDaegu">
          <Logo />
        </Link>
        {/* 캐치프레이즈 (2026-11 팀 확정, 화면 언어별) */}
        <p className="brand-tagline">{t('header.tagline')}</p>
      </div>
      {/* 좁은 화면(860px 이하) 메뉴 버튼 — 넓은 화면은 왼쪽 메뉴가 항상 보여 숨김 */}
      <button
        type="button"
        className="nav-toggle"
        aria-label={t('nav.title')}
        aria-expanded={navOpen}
        aria-controls="site-nav"
        onClick={onToggleNav}
      >
        <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
          <path d="M4 7h16M4 12h16M4 17h16" />
        </svg>
        {unread > 0 && <span className="nav-toggle-dot" aria-label={t('notify.newCount', { count: unread })} />}
      </button>
      <div className="header-actions">
        <label className="header-select">
          <span className="visually-hidden">{t('header.language')}</span>
          <select value={i18n.language} onChange={(e) => i18n.changeLanguage(e.target.value)}>
            {LANGUAGES.map((l) => (
              <option key={l.code} value={l.code}>
                {l.label}
              </option>
            ))}
          </select>
        </label>
        <label className="header-select">
          <span className="visually-hidden">{t('header.currency')}</span>
          <select value={currency} onChange={(e) => setCurrency(e.target.value as Currency)}>
            {CURRENCIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>
        {user && !user.demo && <NotificationBell />}
        {user ? (
          <button type="button" className="header-button" onClick={logout}>
            {t('auth.logout')}
          </button>
        ) : (
          // 로그인 뒤 지금 보던 페이지로 돌아오게 (로그인 화면에서 누르면 그대로)
          <Link to="/login" state={here === '/login' ? location.state : { from: here + location.search }} className="header-button">
            {t('header.login')}
          </Link>
        )}
      </div>
    </header>
  );
}
