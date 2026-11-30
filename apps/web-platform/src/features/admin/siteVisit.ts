import { API_BASE } from '../../components/api';

// 사이트 방문 기록 (관리자 페이지 '오늘 접속자', 11/30). 브라우저마다 하루 1번만 보냄
// 개인정보 없음: 하루마다 새로 만드는 무작위 값만 (백엔드 POST /site-visits, page_events와 같은 규칙)
const KEY = 'siteVisit';

function todayKst(): string {
  return new Date(Date.now() + 9 * 3600_000).toISOString().slice(0, 10);
}

export function recordSiteVisit(): void {
  try {
    const day = todayKst();
    if (localStorage.getItem(KEY) === day) return;
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    const visitorKey = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
    fetch(`${API_BASE}/site-visits`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ visitor_key: visitorKey }),
      keepalive: true,
    })
      .then((r) => r.ok && localStorage.setItem(KEY, day))
      .catch(() => {}); // 서버가 꺼져 있어도 화면은 그대로 (다음 방문 때 다시)
  } catch {
    // 저장소를 못 쓰는 브라우저(사생활 보호 모드 등)는 세지 않음
  }
}
