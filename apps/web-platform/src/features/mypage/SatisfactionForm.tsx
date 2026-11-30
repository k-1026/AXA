import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ApiError } from '../../components/api';
import { useAuth } from '../../components/auth';
import { rateVisit } from '../consult/bookingApi';

// 방문 뒤 만족도 (11/30 B·C 묶음): 배민처럼 별점(필수) → 좋았던 점/아쉬운 점 고르기(선택, 건너뛰어도 됨) → 보내기
// 병원에만 전달되고 공개되지 않음 (compliance: 후기·만족도 공개 X). 글은 받지 않음. 서버 예약(실제 회원)만
const TAGS = ['kind', 'explain', 'interpreter', 'wait', 'price', 'facility', 'aftercare'] as const; // = 서버 SAT_TAGS

export function SatisfactionForm({ serverId, done: sentBefore }: { serverId: string; done: boolean }) {
  const { t } = useTranslation();
  const { token } = useAuth();
  // 보냈는지는 서버 값(sentBefore) 또는 여기서 방금 보낸 것 — 복사해 두지 않음 (11/30 최종 검토: 나중에 서버가 보냈음으로 바뀌어도 버튼이 다시 보였음)
  const [sentHere, setSentHere] = useState(false);
  const done = sentBefore || sentHere;
  const [open, setOpen] = useState(false);
  const [score, setScore] = useState(0);
  const [tags, setTags] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);

  if (!token) return null;
  if (done) return <p className="sat-done">✓ {t('mypage.visits.rateDone')}</p>;
  if (!open) {
    return (
      <button type="button" className="visit-button sat-open" onClick={() => setOpen(true)}>
        ★ {t('mypage.visits.rate')}
      </button>
    );
  }

  // 좋았던 점(4~5점) ↔ 아쉬운 점(1~3점)이 바뀌면 고른 칩을 비움
  const pick = (n: number) => {
    if (score && (n >= 4) !== (score >= 4)) setTags([]);
    setScore(n);
  };
  const toggle = (tag: string) => setTags((s) => (s.includes(tag) ? s.filter((x) => x !== tag) : [...s, tag]));
  const send = async () => {
    if (!score) return;
    setBusy(true);
    setError(false);
    try {
      await rateVisit(token, serverId, score, tags);
      setSentHere(true);
    } catch (e) {
      if (e instanceof ApiError && e.code === 'satisfaction.exists') setSentHere(true); // 다른 기기에서 이미 보냄
      else setError(true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="sat-form">
      <h4 className="visit-mine-title">{t('mypage.visits.rateTitle')}</h4>
      <div className="sat-stars" role="radiogroup" aria-label={t('mypage.visits.rateTitle')}>
        {[1, 2, 3, 4, 5].map((n) => (
          <button key={n} type="button" role="radio" aria-checked={score === n} aria-label={t('mypage.visits.rateStar', { n })}
            className={n <= score ? 'is-on' : ''} onClick={() => pick(n)}>★</button>
        ))}
      </div>
      {score > 0 && (
        <>
          <p className="sat-q">
            {t(score >= 4 ? 'mypage.visits.rateGood' : 'mypage.visits.rateBad')} <span>{t('mypage.visits.rateOptional')}</span>
          </p>
          <div className="sat-chips">
            {TAGS.map((tag) => (
              <button key={tag} type="button" aria-pressed={tags.includes(tag)} className={tags.includes(tag) ? 'is-on' : ''}
                onClick={() => toggle(tag)}>{t(`satTag.${tag}`)}</button>
            ))}
          </div>
        </>
      )}
      <p className="sat-note">{t('mypage.visits.ratePrivate')}</p>
      {error && <p className="sat-error" role="alert">{t('mypage.visits.rateError')}</p>}
      <div className="visit-actions">
        <button type="button" className="visit-button" onClick={() => setOpen(false)}>{t('mypage.visits.cancel')}</button>
        <button type="button" className="visit-button is-primary" disabled={!score || busy} onClick={send}>
          {t('mypage.visits.rateSend')}
        </button>
      </div>
    </div>
  );
}
