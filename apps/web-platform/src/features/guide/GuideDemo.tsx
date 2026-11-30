import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { LANGUAGES } from '../../i18n';

// 가이드북 단계별 "움짤" (2026-11-30): 실제 화면을 아주 단순하게 그린 그림이 6초마다 반복돼요.
// - 한 그림에 장면은 2~3개만 (gd-a1 → gd-a2 → gd-a3), 글자는 크게
// - 이미지·GIF 대신 HTML+CSS 애니메이션 → 6개 언어 문구가 그대로 들어가고 파일이 가벼워요
// - 동작 줄이기(prefers-reduced-motion) 설정이면 움직이지 않고 마지막 장면만 보여요
// - 설명은 옆 글(guide.s.*)에 다 있어서 그림은 장식(aria-hidden). 병원 이름은 "예시"로만

// 언어 메뉴에 보이는 이름 그대로
const LANGS = LANGUAGES.map((l) => l.label);

export type GuideKey = 'about' | 'start' | 'find' | 'chatbot' | 'booking' | 'before' | 'after' | 'safety';

export function GuideDemo({ kind }: { kind: GuideKey }) {
  const { t, i18n } = useTranslation();
  const d = (k: string) => t(`guide.demo.${k}`);
  const hospital = d('hospital');

  const scenes: Record<GuideKey, ReactNode> = {
    about: (
      <>
      <div className="gd-row is-small">
        <span className="gd-tile gd-a1">
          <span className="gd-emoji">🔍</span>
          {d('about.find')}
        </span>
        <span className="gd-arrow gd-a2">→</span>
        <span className="gd-tile gd-a2">
          <span className="gd-emoji">💬</span>
          {d('about.ask')}
        </span>
        <span className="gd-arrow gd-a3">→</span>
        <span className="gd-tile gd-a3">
          <span className="gd-emoji">📅</span>
          {d('about.book')}
        </span>
      </div>
      {/* 언어 메뉴: 6개 언어가 차례로 선택되는 모습 (실제 헤더의 언어·통화 선택과 같은 모양) */}
      <div className="gd-langbar">
        <span className="gd-select">🌐 {LANGUAGES.find((l) => l.code === i18n.language)?.label ?? LANGS[0]} ▾</span>
        <span className="gd-select">KRW ▾</span>
      </div>
      <div className="gd-langs">
        {LANGS.map((l, i) => (
          <span key={l} className="gd-lang" style={{ animationDelay: `${i}s` }}>
            {l}
          </span>
        ))}
      </div>
      </>
    ),
    start: (
      <div className="gd-form">
        {(['q1', 'q2', 'q3'] as const).map((q) => (
          <div key={q} className="gd-q">
            <span>{d(`start.${q}`)}</span>
            <span className="gd-tick gd-a1">✓ {d('start.no')}</span>
          </div>
        ))}
        <span className="gd-done gd-a2">🎉 {d('start.done')}</span>
      </div>
    ),
    find: (
      <div className="gd-map">
        <span className="gd-dot is-green" style={{ left: '20%', top: '28%' }} />
        <span className="gd-dot is-purple" style={{ left: '78%', top: '24%' }} />
        <span className="gd-dot is-gray" style={{ left: '82%', top: '72%' }} />
        <span className="gd-dot is-target" style={{ left: '46%', top: '34%' }} />
        <span className="gd-cursor" />
        <div className="gd-popup gd-a2">
          <strong>{hospital}</strong>
          <span className="gd-chips">
            <span className="gd-chip is-pink">{d('find.dept')}</span>
            <span className="gd-chip">{d('find.lang')}</span>
          </span>
        </div>
      </div>
    ),
    chatbot: (
      <div className="gd-chat">
        <span className="gd-bubble is-me gd-a1">{d('chatbot.user')}</span>
        <span className="gd-bubble is-bot gd-a2">
          <b>🤖 {d('chatbot.name')}</b>
          {d('chatbot.bot')}
          <span className="gd-mini-card">🏥 {hospital}</span>
        </span>
      </div>
    ),
    booking: (
      <div className="gd-row">
        <span className="gd-tile gd-a1">
          <span className="gd-emoji">📤</span>
          {d('booking.sent')}
        </span>
        <span className="gd-arrow gd-a2">→</span>
        <span className="gd-tile is-wait gd-a2">
          <span className="gd-emoji">⏳</span>
          {d('booking.pending')}
        </span>
        <span className="gd-arrow gd-a3">→</span>
        <span className="gd-tile is-ok gd-a3">
          <span className="gd-emoji">✅</span>
          {d('booking.confirmed')}
        </span>
      </div>
    ),
    before: (
      <div className="gd-notify">
        <span className="gd-bell">
          🔔<span className="gd-badge gd-a1">1</span>
        </span>
        <span className="gd-toast gd-a2">⏰ {d('before.toast')}</span>
      </div>
    ),
    after: (
      <div className="gd-chat">
        <span className="gd-status-ok gd-a1">✓ {d('after.visited')}</span>
        <span className="gd-bubble is-bot gd-a2">
          <b>👩‍⚕️ {d('after.doctor')}</b>
          {d('after.msg')}
        </span>
      </div>
    ),
    safety: (
      <div className="gd-safety-box">
        <span className="gd-call">📞 119</span>
        <span className="gd-safety-text">{d('safety.hint')}</span>
      </div>
    ),
  };

  return (
    <figure className={`guide-demo gd-${kind}`} aria-hidden="true">
      {scenes[kind]}
      <figcaption className="gd-tag">{d('example')}</figcaption>
    </figure>
  );
}
