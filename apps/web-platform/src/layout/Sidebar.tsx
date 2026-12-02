import { useEffect, useRef, useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useNotifications } from '../features/notifications/NotificationsProvider';

const NAV_ITEMS = [
  { to: '/', key: 'main' },
  { to: '/hospitals', key: 'hospitals' },
  { to: '/prices', key: 'prices' },
  { to: '/chatbot', key: 'chatbot' },
  { to: '/booking', key: 'booking' },
  { to: '/aftercare', key: 'aftercare' },
  { to: '/mypage', key: 'mypage' },
  { to: '/guide', key: 'guide' }, // 가이드북: 이용 방법 (로그인 없이)
] as const;

interface Props {
  open: boolean; // 좁은 화면: 햄버거 버튼으로 연 상태
  onClose: () => void;
}

export function Sidebar({ open, onClose }: Props) {
  const { t } = useTranslation();
  const { countFor } = useNotifications();
  // 메뉴 옆 새 알림 수: 상담·예약 = 상태 바뀜 + 병원 답장, 사후 관리 = 병원 메시지
  const badge = (key: string) => (key === 'booking' ? countFor('/booking') + countFor('/mypage/bookings') : key === 'aftercare' ? countFor('/aftercare') : 0);

  // 휴대폰·태블릿에서는 가로로 넘기는 메뉴: 지금 화면 메뉴가 보이게 옮기고, 더 있는 쪽 끝을 흐리게
  const navRef = useRef<HTMLElement>(null);
  const { pathname } = useLocation();
  const [more, setMore] = useState({ left: false, right: false });

  useEffect(() => {
    const nav = navRef.current;
    if (!nav) return;
    const update = () => {
      const max = nav.scrollWidth - nav.clientWidth;
      setMore({ left: nav.scrollLeft > 4, right: nav.scrollLeft < max - 4 });
    };
    update();
    nav.addEventListener('scroll', update, { passive: true });
    window.addEventListener('resize', update);
    return () => {
      nav.removeEventListener('scroll', update);
      window.removeEventListener('resize', update);
    };
  }, []);

  useEffect(() => {
    const nav = navRef.current;
    const active = nav?.querySelector<HTMLElement>('a.active');
    if (!nav || !active || nav.scrollWidth <= nav.clientWidth) return;
    // 페이지 세로 위치는 그대로 두고 메뉴 줄만 가로로 이동
    const offset = active.getBoundingClientRect().left - nav.getBoundingClientRect().left + nav.scrollLeft;
    nav.scrollTo({ left: offset - (nav.clientWidth - active.offsetWidth) / 2 });
  }, [pathname]);

  const cls = ['sidebar', open && 'is-open', more.left && 'more-left', more.right && 'more-right'].filter(Boolean).join(' ');

  return (
    <nav ref={navRef} id="site-nav" className={cls} aria-label={t('nav.title')}>
      <p className="sidebar-title">{t('nav.title')}</p>
      <button type="button" className="sidebar-close" onClick={onClose} aria-label={t('dock.close')}>
        ×
      </button>
      <ul>
        {NAV_ITEMS.map((item) => (
          <li key={item.to}>
            <NavLink to={item.to} end={item.to === '/'}>
              {t(`nav.${item.key}`)}
              {badge(item.key) > 0 && (
                <span className="nav-badge" aria-label={t('notify.newCount', { count: badge(item.key) })}>
                  {badge(item.key)}
                </span>
              )}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}
