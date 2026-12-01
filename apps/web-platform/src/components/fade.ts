// 화면 바뀜을 부드럽게 (12/1, 챗봇 예약 따라가기가 "툭툭 끊긴다"는 피드백)
// - 지원 브라우저(Chrome·Edge·Safari 18+): View Transitions — 이전 화면이 흐려지며 새 화면이 나타남 (페이드 아웃 → 인)
// - 그 밖: 바꾼 뒤 본문(.app-main)만 페이드 인
// - "동작 줄이기"를 켠 사용자는 그대로 바로 바꿈
// 길이·곡선은 styles.css ::view-transition-* · .page-fade-in
import { flushSync } from 'react-dom';

type VTDocument = Document & { startViewTransition?: (update: () => void) => unknown };

const reduced = () => typeof window !== 'undefined' && !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

export function withFade(update: () => void): void {
  if (typeof document === 'undefined' || reduced()) return update();
  const d = document as VTDocument;
  if (d.startViewTransition) {
    // 새 화면을 그 자리에서 그려야 전환이 새 화면을 찍음 → flushSync
    d.startViewTransition(() => flushSync(update));
    return;
  }
  update();
  const main = document.querySelector<HTMLElement>('.app-main');
  if (!main) return;
  main.classList.remove('page-fade-in');
  void main.offsetWidth; // 애니메이션 다시 시작
  main.classList.add('page-fade-in');
  main.addEventListener('animationend', () => main.classList.remove('page-fade-in'), { once: true });
}
