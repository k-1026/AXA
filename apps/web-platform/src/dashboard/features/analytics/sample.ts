// 프로토타입용 가상 병원과 운영 예시 데이터. 실제 병원·실제 환자 데이터가 아님 → 화면에 "예시" 배지
import type { DeptKey } from './types';

export const SAMPLE_DISTRICT = '수성구';

// 우리 병원 진료시간 (예시) — 대구 같은 진료과와 비교할 때 씀
export const SAMPLE_HOURS = { night: true, saturday: true, sunday: false };

// 병원 정보 등록 상태 (초기 화면 설정 항목)
export type SetupItem = { key: string; label: string; hint: string; done: boolean; from?: string };
export const SETUP_ITEMS: SetupItem[] = [
  { key: 'hours', label: '진료시간', hint: '심평원 신고 시간을 불러왔어요. 점심·접수 마감만 확인해 주세요', done: true, from: '심평원' },
  { key: 'homepage', label: '홈페이지·SNS', hint: '홈페이지 1개, 인스타그램 1개 연결됨', done: true, from: '팀 수집' },
  { key: 'registration', label: '유치의료기관 등록번호', hint: '등록번호를 확인하면 환자 화면에 "등록 유치의료기관"이 표시돼요', done: false },
  { key: 'languages', label: '통역 가능 언어', hint: '병원에서 직접 응대 가능한 언어와 통역 연결 방법', done: false },
  { key: 'consultHours', label: '상담 가능 시간', hint: '이 시간 기준으로 첫 답변 시간을 계산해요', done: true },
  { key: 'slots', label: '예약 가능 일정', hint: '요일·시간대별로 받을 수 있는 예약 수', done: false },
  { key: 'price', label: '가격 안내', hint: '진료항목별 가격 범위 또는 "견적 요청" 안내', done: false },
];

// ── 운영 후 예시 ──
export const CHANNELS = [
  { name: '메디대구 지도·목록', visits: 610, consults: 41, bookings: 16 },
  { name: '인스타그램 링크', visits: 380, consults: 29, bookings: 5 },
  { name: '블로그 링크', visits: 150, consults: 9, bookings: 6 },
  { name: '유치업체 A 링크', visits: 100, consults: 7, bookings: 4 },
];

// 합계는 위 CHANNELS와 같게 (상담 86 · 예약 31). 일본어 추가 (11/30)
export const LANGUAGES = [
  { name: '중국어(번체)', consults: 28, bookings: 12 },
  { name: '영어', consults: 20, bookings: 8 },
  { name: '중국어(간체)', consults: 16, bookings: 5 },
  { name: '베트남어', consults: 11, bookings: 1 },
  { name: '일본어', consults: 8, bookings: 3 },
  { name: '한국어', consults: 3, bookings: 2 },
];

export const TREATMENTS: Record<DeptKey, { name: string; views: number; consults: number }[]> = {
  dermatology: [
    { name: '피코 토닝', views: 420, consults: 26 },
    { name: '리프팅 (HIFU)', views: 360, consults: 9 },
    { name: '보톡스', views: 240, consults: 21 },
    { name: '여드름 흉터', views: 150, consults: 12 },
  ],
  internal: [
    { name: '건강검진', views: 380, consults: 28 },
    { name: '위·대장 내시경', views: 300, consults: 8 },
    { name: '예방접종', views: 170, consults: 15 },
    { name: '초음파 검사', views: 140, consults: 11 },
  ],
  ophthalmology: [
    { name: '라식·라섹', views: 450, consults: 25 },
    { name: '스마일 라식', views: 330, consults: 7 },
    { name: '백내장 (다초점)', views: 190, consults: 14 },
    { name: '드림렌즈', views: 90, consults: 6 },
  ],
};

export const BUTTONS = [
  { name: '상담하기', n: 214 },
  { name: '길찾기', n: 168 },
  { name: '전화', n: 95 },
  { name: '찜', n: 88 },
  { name: '홈페이지', n: 61 },
];

export const PRE_VISIT_QUESTIONS = [
  { name: '통역이 되나요?', n: 19, fix: '상세페이지에 응대 언어 표시' },
  { name: '카드·위챗페이 결제', n: 14, fix: '결제 수단 안내 추가' },
  { name: '위치·주차', n: 11, fix: '지하철역 기준 길 안내' },
  { name: '예상 비용', n: 10, fix: '항목별 가격 범위 등록' },
];

export const FIRST_REPLY = { medianMin: 160, prevMedianMin: 210, within1h: 38, outsideHours: 27 };

export const CANCEL_REASONS = [
  { name: '일정 변경', n: 6 },
  { name: '비용', n: 3 },
  { name: '통역', n: 2 },
  { name: '다른 병원 선택', n: 2 },
  { name: '교통', n: 1 },
  { name: '기타·미응답', n: 3 },
];

export const REPEAT_CHANGES = 3;

// 희망 요일별 신청 수와 확정 수
export const PREFERRED_DAYS = [
  { name: '월', req: 5, ok: 4 },
  { name: '화', req: 4, ok: 3 },
  { name: '수', req: 6, ok: 5 },
  { name: '목', req: 5, ok: 4 },
  { name: '금', req: 9, ok: 6 },
  { name: '토', req: 17, ok: 8 },
  { name: '일', req: 2, ok: 1 },
];

export const AFTERCARE_KEYWORDS = [
  { name: '안내 부족', now: 7, prev: 4 },
  { name: '재방문 일정', now: 6, prev: 6 },
  { name: '통역', now: 4, prev: 5 },
  { name: '비용 설명', now: 3, prev: 1 },
  { name: '대기시간', now: 2, prev: 3 },
];

export const SATISFACTION = { score: 4.6, responses: 17 };
// 사후관리 평균 첫 답변 (분, 옛 대시보드 예시 5시간 40분) — 목록 API에 메시지 시각이 없어 예시 (대화별 조회는 열람 기록이 남아 쓰지 않음)
export const AFTERCARE_FIRST_REPLY_MIN = 340;

// ── 홈: 메디대구 전체 이용자 중 우리 병원 (옛 대시보드 통계 탭 예시값) ── 비율만, 다른 병원 순위·숫자는 안 보여 줌
export const PLATFORM_SHARE = [
  { label: '병원 페이지 방문자 비중', pct: 4.1 },
  { label: '상담 요청 비중', pct: 5.3 },
  { label: '같은 진료과 안에서 방문자 비중', pct: 11.8 },
];

// ── 진료·결제 확인: 월별 확인 완료 매출 (예시, 최근 12개월 · 부가세 제외 진료비) ── 결제 확인 API 생기면 GET /tenant/revenue/monthly 로 교체
// 이번 달(11월)은 결제 확인 현황 카드와 같은 값 (21건 · ₩15,330,000 · 확인 중 ₩3,060,000)
export const MONTHLY_REVENUE: { month: string; revenue: number; count: number; checking?: number }[] = [
  { month: '2025-12', revenue: 4380000, count: 6 },
  { month: '2026-01', revenue: 3650000, count: 5 },
  { month: '2026-02', revenue: 5110000, count: 7 },
  { month: '2026-03', revenue: 6570000, count: 9 },
  { month: '2026-04', revenue: 8030000, count: 11 },
  { month: '2026-05', revenue: 7300000, count: 10 },
  { month: '2026-06', revenue: 9490000, count: 13 },
  { month: '2026-07', revenue: 10950000, count: 15 },
  { month: '2026-08', revenue: 12410000, count: 17 },
  { month: '2026-09', revenue: 11680000, count: 16 },
  { month: '2026-10', revenue: 13690000, count: 18 },
  { month: '2026-11', revenue: 15330000, count: 21, checking: 3060000 },
];

// ── 사후관리 처리 현황: 로그인 없는 미리보기(?preview=1)에서 보여 주는 예시 대화 목록 (실명·실제 환자 정보 없음) ──
const hAgo = (h: number) => new Date(Date.now() - h * 3600e3).toISOString();
export const SAMPLE_AFTERCARE_THREADS = () => [
  { id: '7c2a-d1', request_id: '1a7c-r1', status: 'new' as const, tags: [], summary: '레이저 토닝 이틀 뒤 붉은기 문의', lang: 'zh-TW', nationality: 'TW', treatment: 'laser_toning', visited_slot: hAgo(50), last_message_at: hAgo(1.5), last_message: '還是有點紅，正常嗎？', unanswered: 1 },
  { id: 'b41e-d2', request_id: '58b0-r2', status: 'in_progress' as const, tags: ['붓기'], summary: '보톡스 후 붓기 경과 확인 중', lang: 'vi', nationality: 'VN', treatment: 'botox', visited_slot: hAgo(170), last_message_at: hAgo(26), last_message: 'Cảm ơn bác sĩ', unanswered: 0 },
  { id: 'e9d3-d3', request_id: 'c3e2-r3', status: 'new' as const, tags: [], summary: '귀국 후 연고 사용 기간 문의', lang: 'en', nationality: 'MN', treatment: 'acne_scar', visited_slot: hAgo(340), last_message_at: hAgo(6), last_message: 'How long should I keep using the ointment?', unanswered: 2 },
  { id: '2b6f-d5', request_id: '7e19-r5', status: 'in_progress' as const, tags: [], summary: '기미 치료 후 색소 변화 문의', lang: 'ja', nationality: 'JP', treatment: 'melasma', visited_slot: hAgo(120), last_message_at: hAgo(3), last_message: 'まだ少し赤いです', unanswered: 1 },
  { id: '35f8-d4', request_id: '9d41-r4', status: 'resolved' as const, tags: ['붓기', '재방문 일정'], summary: '필러 후 붓기 — 해결', lang: 'zh-CN', nationality: 'CN', treatment: 'filler', visited_slot: hAgo(600), last_message_at: hAgo(300), last_message: '好多了，谢谢', unanswered: 0 },
];

// "지난달 한마디" 미리보기 예시값 (insight.ts, 로그인 없는 미리보기에서만 · "예시" 배지). 집계 API와 같은 모양
export const INSIGHT_SAMPLE = {
  topics: [{ topic: 'interpreter', n: 19 }, { topic: 'payment', n: 14 }, { topic: 'parking', n: 12 }, { topic: 'cost', n: 10 }],
  topicsPrev: [{ topic: 'interpreter', n: 21 }, { topic: 'payment', n: 12 }, { topic: 'parking', n: 5 }, { topic: 'cost', n: 9 }],
  reply: { medianMin: 160, outsideHours: 27, n: 41 },
  replyPrevMin: 210,
  keywords: [{ tag: '안내 부족', now: 7 }, { tag: '재방문 일정', now: 6 }, { tag: '붓기', now: 9 }],
  keywordsPrev: [{ tag: '안내 부족', now: 4 }, { tag: '재방문 일정', now: 6 }, { tag: '붓기', now: 3 }],
  languages: [{ lang: 'zh-TW', consults: 14 }, { lang: 'vi', consults: 11 }, { lang: 'en', consults: 8 }],
  gaps: { parking: true, languages: ['ko', 'en', 'zh-TW'], hours: false, contact: false },
};
