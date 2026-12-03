import { useTranslation } from 'react-i18next';
import { LegalLinks } from '../features/legal/LegalLinks';

const CONTACT_EMAIL = 'indeok419@naver.com';

export function Footer({ chat = false }: { chat?: boolean }) {
  const { t } = useTranslation();

  return (
    <footer className={chat ? 'site-footer is-chat-footer' : 'site-footer'}>
      <div className="footer-main">
        <section className="footer-about">
          <h2 className="footer-team-name">Team AXA</h2>
          <p>{t('footer.about')}</p>
          <p>{t('footer.service')}</p>
        </section>
        <section className="footer-info">
          <p className="footer-contact">
            {t('footer.contact')}: <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>
          </p>
          <p className="footer-address">
            {t('footer.addressLabel')}: {t('footer.address')}
          </p>
          <p className="footer-notice">{t('footer.disclaimer')}</p>
          <p>{t('footer.source')}</p>
          <p>{t('footer.emergency')}</p>
        </section>
      </div>
      {/* 약관·개인정보 처리방침은 모든 화면 푸터에서 (전에는 마이페이지 등 일부 화면에만 있었음) */}
      <LegalLinks />
      <p className="footer-team">
        © 2026 MediDaegu · Team AXA · AX Native Bootcamp
      </p>
    </footer>
  );
}
