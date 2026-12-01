import type { ReactNode } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../../components/auth';
import { PageLoading } from '../../components/PageLoading';
import { HospitalHeartIcon } from './icons';

// 마이페이지는 로그인한 사람에게만 보여준다. 로그인 전에는 안내만 표시
export function RequireLogin({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const { user, ready } = useAuth();
  const location = useLocation();

  if (user) return <>{children}</>;
  // 저장된 로그인 확인 중: 로그인 안내가 잠깐 보였다 사라지지 않게 안내 대신 기다림 표시 (12/1 — 전에는 빈 화면)
  if (!ready) return <PageLoading label={t('auth.checking')} />;

  return (
    <section className="mp-card mp-login-required">
      <span className="mp-stat-icon tone-blue">
        <HospitalHeartIcon />
      </span>
      <h1>{t('auth.requiredTitle')}</h1>
      <p>{t('auth.requiredDesc')}</p>
      <Link to="/login" state={{ from: location.pathname + location.search }} className="mp-login-button">
        {t('header.login')}
      </Link>
    </section>
  );
}
