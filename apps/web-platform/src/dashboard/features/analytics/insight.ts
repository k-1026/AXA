// "지난달 한마디" (12/1 제안서 A안 · docs/대시보드-AI-한마디-적용검토-2026-12-01.md)
// 탭 머리 아래에 지난달 집계로 고른 추천 1문장 + 근거 + (고칠 칸이 있으면) 바로가기.
// - 숫자·순서는 코드가 정한다 (LLM 안 씀 → 같은 데이터면 같은 문장). AI는 사후관리 대화 요약에서 키워드를 뽑는 데만 쓰임 (assist.py)
// - 기간: 지난달 1일~말일, 비교는 그 전달 1일~말일 (서버의 "같은 길이 직전 기간"이 아니라 달력 달 — API를 두 번 부름)
// - 표본: 항목 5건 이상만 후보 (ui.tsx SMALL, 서버 소표본 기준과 같음). 후보가 없으면 카드를 숨김
// - 점수 = 건수 × (고칠 칸이 비었으면 2) × (그 전달보다 늘었으면 1.5). 1등만 보여 줌
// - 의료 내용은 쓰지 않음: "무엇을 안내하면 좋겠다"까지만 (ai/agent/prompts/hospital.py · docs/compliance.md 2-5)
import { TOPIC } from './bookingShared';
import { SMALL } from './ui';

export type Field = 'contact' | 'languages' | 'hours' | 'parking';
// action: field = 마이 병원의 그 칸으로 · href = 그 주소로 (예: 회원 등급 → #myhospital)
export type Insight = { text: string; evidence: string; action?: { label: string; field?: Field; href?: string }; score: number };

// 집계 API에서 쓰는 부분만 (analyticsApi.ts 타입의 일부)
export type TopicCount = { topic: string; n: number };
export type FirstReply = { medianMin: number | null; outsideHours: number | null; n: number };
export type Keyword = { tag: string; now: number };
export type LangCount = { lang: string; consults: number | null };
// 마이 병원 칸이 비었는지 (hospitals.json + 병원이 고친 값)
export type HospitalGaps = { parking: boolean; languages: string[]; hours: boolean; contact: boolean };

const FIELD_LABEL: Record<Field, string> = { contact: '주소·연락처', languages: '응대 언어', hours: '진료시간', parking: '주차 안내' };
// 방문 전 질문 주제 → 마이 병원에서 고칠 칸 (없는 주제는 문장만, 버튼 없음)
const TOPIC_FIELD: Partial<Record<string, Field>> = { parking: 'parking', interpreter: 'languages', location: 'contact', schedule: 'hours' };
const LANG_NAME: Record<string, string> = {
  en: '영어', 'zh-CN': '중국어(간체)', 'zh-TW': '중국어(번체)', ja: '일본어', vi: '베트남어', ru: '러시아어', mn: '몽골어', th: '태국어',
};

// ---- 기간 ----
const pad = (n: number) => String(n).padStart(2, '0');
const monthOf = (y: number, m: number) => {
  // m: 1~12 (범위 밖이면 연도를 넘김)
  const d = new Date(Date.UTC(y, m - 1, 1));
  const yy = d.getUTCFullYear(), mm = d.getUTCMonth() + 1;
  const last = new Date(Date.UTC(yy, mm, 0)).getUTCDate();
  return { from: `${yy}-${pad(mm)}-01`, to: `${yy}-${pad(mm)}-${pad(last)}`, label: `${mm}월` };
};
// today = 'YYYY-MM-DD' (한국 날짜) → 지난달 · 그 전달
export function lastMonths(today: string) {
  const y = +today.slice(0, 4), m = +today.slice(5, 7);
  return { now: monthOf(y, m - 1), prev: monthOf(y, m - 2) };
}
export type Months = ReturnType<typeof lastMonths>;

// ---- 공통 ----
const fieldEmpty = (f: Field, g: HospitalGaps) =>
  f === 'languages' ? g.languages.filter((x) => x !== 'ko').length === 0 : g[f];
const best = (xs: Insight[]): Insight | null => xs.reduce<Insight | null>((a, x) => (!a || x.score > a.score ? x : a), null);
const vsPrev = (n: number, prev: number | undefined, mo: Months) =>
  prev == null ? '' : n > prev ? `으로 ${mo.prev.label}(${prev}건)보다 늘었어요` : `이에요 (${mo.prev.label} ${prev}건)`;
// 받침에 맞는 조사 (마지막 한글 글자 기준): j('주차', '을', '를') → '주차를'
export const j = (w: string, a: string, b: string) => {
  const h = [...w].reverse().find((ch) => ch >= '가' && ch <= '힣');
  return w + (h && (h.charCodeAt(0) - 0xac00) % 28 ? a : b);
};
const hmText = (min: number) => (min >= 60 ? `${Math.floor(min / 60)}시간${min % 60 ? ` ${min % 60}분` : ''}` : `${min}분`);

// 방문 전 질문 주제 후보 (상담·예약 탭)
function topicCandidates(now: TopicCount[], prev: TopicCount[] | null, gaps: HospitalGaps | null, mo: Months): Insight[] {
  return now.filter((t) => t.n >= SMALL && TOPIC[t.topic] && t.topic !== 'other').map((t) => {
    const p = prev ? prev.find((x) => x.topic === t.topic)?.n ?? 0 : undefined;
    const field = TOPIC_FIELD[t.topic];
    const empty = !!(field && gaps && fieldEmpty(field, gaps));
    const rose = p != null && t.n > p;
    const { name, fix } = TOPIC[t.topic];
    const tail = empty && field ? `마이 병원의 ${j(FIELD_LABEL[field], '이', '가')} 비어 있어요 — 채워 두는 걸 추천해요 (${fix}).` : `${j(fix, '을', '를')} 추천해요.`;
    return {
      text: `‘${name}’${j(name, '을', '를').slice(name.length)} 묻는 방문 전 질문이 ${t.n}건${vsPrev(t.n, p, mo) || '이에요'}. ${tail}`,
      evidence: `근거: ${mo.now.label} 방문 전 질문 중 ‘${name}’ ${t.n}건${p != null ? ` · ${mo.prev.label} ${p}건` : ''} (키워드 규칙 분류)`,
      action: field ? { label: `${FIELD_LABEL[field]} ${empty ? '채우기' : '확인'} →`, field } : undefined,
      score: t.n * (empty ? 2 : 1) * (rose ? 1.5 : 1),
    };
  });
}

// 상담·예약: 질문 주제 + 첫 답장 시간
export function bookingInsight(a: {
  topics: TopicCount[]; topicsPrev: TopicCount[] | null; reply: FirstReply | null; replyPrevMin: number | null;
  gaps: HospitalGaps | null; months: Months;
}): Insight | null {
  const c = topicCandidates(a.topics, a.topicsPrev, a.gaps, a.months);
  const r = a.reply;
  // 첫 답장: 5건 이상이고 그 전달보다 30분 이상 늘었을 때. 점수 = 진료시간 밖에 온 요청 수 × 1.5 (늘어난 경우만 후보라서)
  if (r && r.n >= SMALL && r.medianMin != null && a.replyPrevMin != null && r.medianMin - a.replyPrevMin >= 30) {
    const out = r.outsideHours ?? 0;
    const many = out >= 30; // outsideHours는 % (analytics.py)
    const hoursEmpty = !!a.gaps && a.gaps.hours;
    c.push({
      text: `첫 답장까지 걸린 시간(중앙값)이 ${hmText(r.medianMin)}으로 ${a.months.prev.label}보다 ${hmText(r.medianMin - a.replyPrevMin)} 늘었어요. `
        + (many ? `문의의 ${out}%가 진료시간 밖에 와요 — 마이 병원의 진료시간·접수 마감이 맞는지 확인하는 걸 추천해요.` : '오래 기다린 요청부터 답하도록 담당자·확인 시간을 정해 두는 걸 추천해요.'),
      evidence: `근거: ${a.months.now.label} 상담 요청 ${r.n}건의 첫 답장 중앙값 ${hmText(r.medianMin)} · ${a.months.prev.label} ${hmText(a.replyPrevMin)} (진료시간 기준)`,
      action: many ? { label: '진료시간 확인 →', field: 'hours' } : undefined,
      score: Math.max(1, Math.round((r.n * out) / 100)) * (hoursEmpty ? 2 : 1) * 1.5,
    });
  }
  return best(c);
}

// 사후관리: 대화 태그 (직원 태그 + AI 요약 키워드)
export function aftercareInsight(a: { keywords: Keyword[]; keywordsPrev: Keyword[] | null; months: Months }): Insight | null {
  const mo = a.months;
  return best(a.keywords.filter((k) => k.now >= SMALL).map((k) => {
    const p = a.keywordsPrev ? a.keywordsPrev.find((x) => x.tag === k.tag)?.now ?? 0 : undefined;
    const rose = p != null && k.now > p;
    return {
      text: `‘${k.tag}’ 관련 사후관리 대화가 ${k.now}건${vsPrev(k.now, p, mo) || '이에요'}. 시술 후 안내문에 ‘${k.tag}’ 관련 안내를 미리 넣는 걸 추천해요 (안내 내용은 의료진이 작성).`,
      evidence: `근거: ${mo.now.label}에 시작한 사후관리 대화 중 ‘${k.tag}’ ${k.now}건${p != null ? ` · ${mo.prev.label} ${p}건` : ''} (직원 태그 + AI 요약 키워드)`,
      score: k.now * (rose ? 1.5 : 1),
    };
  }));
}

// 마이 병원: 환자가 많이 물었는데 비어 있는 칸 · 상담이 많은데 응대 언어에 없는 언어
export function myHospitalInsight(a: { topics: TopicCount[]; languages: LangCount[]; gaps: HospitalGaps | null; months: Months }): Insight | null {
  if (!a.gaps) return null;
  const g = a.gaps, mo = a.months;
  const c: Insight[] = [];
  for (const t of a.topics) {
    const field = TOPIC_FIELD[t.topic];
    if (!field || t.n < SMALL || !fieldEmpty(field, g)) continue;
    c.push({
      text: `환자가 많이 물은 ‘${TOPIC[t.topic].name}’(${t.n}건)${j(TOPIC[t.topic].name, '과', '와').slice(-1)} 관련된 ${FIELD_LABEL[field]} 칸이 비어 있어요. 먼저 채워 주세요.`,
      evidence: `근거: ${mo.now.label} 방문 전 질문 중 ‘${TOPIC[t.topic].name}’ ${t.n}건`,
      action: { label: `${FIELD_LABEL[field]} 채우기 →`, field },
      score: t.n * 2,
    });
  }
  for (const l of a.languages) {
    if (l.consults == null || l.consults < SMALL || l.lang === 'ko' || g.languages.includes(l.lang)) continue;
    const name = LANG_NAME[l.lang] ?? l.lang;
    c.push({
      text: `${name} 상담이 ${l.consults}건인데 마이 병원 응대 언어에 ${j(name, '이', '가')} 없어요. 직원이 응대할 수 있으면 표시하는 걸 추천해요.`,
      evidence: `근거: ${mo.now.label} ${name} 상담 요청 ${l.consults}건`,
      action: { label: '응대 언어 확인 →', field: 'languages' },
      score: l.consults * 2,
    });
  }
  return best(c);
}

// 진료·결제 확인: 회원 등급 (12/1). 지난달 결제 확인 진료비로 기본·프리미엄 비용(수수료 + 월 회원비)을 견줘 본다
// - 손익분기 = 월 회원비 ÷ 요율 차이 (요금안 v4 가정값: ₩150,000 ÷ 5%p = 월 ₩3,000,000)
// - 지난달 하나만 보면 한 달 반짝일 수 있어 최근 3개월(지난달까지) 중 몇 달이 손익분기를 넘었는지 함께 보여 줌
// - 결제 확인이 한 건도 없으면 숨김. 프리미엄은 연 단위라 "기본이 더 쌌다"는 다음 갱신 때 검토로만 안내
export type RevenueMonth = { month: string; revenue: number; count: number };
type TierInfo = { name: string; rate: number; yearFee: number };
const wonFmt = (n: number) => `₩${Math.round(n).toLocaleString('ko-KR')}`;

export function membershipInsight(a: {
  tier: 'basic' | 'premium'; tiers: Record<'basic' | 'premium', TierInfo>; months: RevenueMonth[]; thisMonth: RevenueMonth | null; mo: Months;
}): Insight | null {
  const { basic, premium } = a.tiers;
  const fee = premium.yearFee / 12;
  const breakEven = Math.round(fee / (basic.rate - premium.rate));
  const last = a.months[a.months.length - 1];
  if (!last || last.count === 0) return null;
  const cost = (r: number, t: TierInfo) => r * t.rate + t.yearFee / 12;
  const saved = cost(last.revenue, basic) - cost(last.revenue, premium); // +면 프리미엄이 쌈
  const over = a.months.filter((m) => m.revenue > breakEven).length;
  const avg = last.revenue / last.count;
  const needCases = Math.max(1, Math.ceil(breakEven / avg));
  const now = a.thisMonth && a.thisMonth.count ? ` 이번 달은 지금까지 ${a.thisMonth.count}건(${wonFmt(a.thisMonth.revenue)})이에요.` : '';
  const head = `${a.mo.now.label} 결제 확인 ${last.count}건 · ${wonFmt(last.revenue)}`;
  const evidence = `근거: ${a.mo.now.label} 결제 확인 진료비 ${wonFmt(last.revenue)}(${last.count}건, 방문월 기준) → 기본 ${Math.round(basic.rate * 100)}% ${wonFmt(cost(last.revenue, basic))} / `
    + `프리미엄 ${Math.round(premium.rate * 100)}% + 월 ${wonFmt(fee)} = ${wonFmt(cost(last.revenue, premium))} · 손익분기 월 ${wonFmt(breakEven)}`
    + ` · 최근 ${a.months.length}개월 중 ${over}개월 넘음 (요율·회원비는 가정값)`;
  const action = { label: '회원 등급 보기 →', href: '#myhospital' };
  if (a.tier === 'basic') {
    if (saved <= 0) {
      return {
        text: `${head}이에요.${now} 월 결제 확인 진료비가 ${wonFmt(breakEven)}(평균 진료비 기준 약 ${needCases}건)을 넘는 달이 이어지면 프리미엄 회원이 더 유리해요.`,
        evidence, score: 1,
      };
    }
    const steady = over >= Math.min(2, a.months.length);
    return {
      text: `${head} — 프리미엄 회원이었다면 수수료와 회원비를 합쳐 ${wonFmt(saved)} 덜 냈어요.${now} `
        + (steady ? '이 정도 거래가 이어지고 있어 프리미엄 업그레이드를 추천해요.' : '한 달 결과라, 다음 달에도 비슷하면 프리미엄 업그레이드를 검토해 보세요.'),
      evidence, action, score: saved,
    };
  }
  if (saved >= 0) {
    return { text: `${head} — 프리미엄 회원이라 기본 회원보다 ${wonFmt(saved)} 덜 냈어요.${now}`, evidence, score: saved };
  }
  return {
    text: `${head} — 이 달은 기본 회원이었다면 ${wonFmt(-saved)} 덜 냈어요.${now} `
      + (over === 0 ? `최근 ${a.months.length}개월 모두 손익분기(${wonFmt(breakEven)}) 아래라 다음 갱신 때 등급을 검토해 보세요.` : '프리미엄은 연 단위라 몇 달 더 지켜보는 걸 추천해요.'),
    evidence, action, score: -saved,
  };
}

// ---- 바로가기: 마이 병원 탭의 해당 칸으로 ----
let pending: Field | null = null;
export const FIELD_EVENT = 'mh-field';
export const SAVED_EVENT = 'mh-saved'; // 마이 병원 저장·되돌리기 → 한마디 다시 계산
export function goToField(f: Field) {
  pending = f;
  if (window.location.hash === '#myhospital') window.dispatchEvent(new Event(FIELD_EVENT));
  else window.location.hash = 'myhospital';
}
export function takePendingField(): Field | null {
  const f = pending;
  pending = null;
  return f;
}
