// "지난달 한마디" 카드 (탭 머리 아래). 규칙·문장은 insight.ts, 여기서는 데이터 불러오기와 표시만
// - 로그인: 지난달·그 전달 집계 API (실제 배지). 로그인 없는 미리보기: sample.ts 예시값 (예시 배지)
// - 불러오는 중·실패·후보 없음(5건 미만 등)이면 카드를 숨김 — 빈 추천을 지어내지 않음
import { useEffect, useState } from 'react';
import { readStaffToken } from '../../../features/staff/staffSession';
import type { Hospital } from '../../../features/hospital/types';
import { previewMode, useAnalytics, type AftercareRes, type BookingRes, type InflowRes } from './analyticsApi';
import { todayKst } from './bookingShared';
import { loadHospitalProfile } from './hospitalProfile';
import { INSIGHT_SAMPLE } from './sample';
import { Badge } from './ui';
import {
  SAVED_EVENT, aftercareInsight, bookingInsight, goToField, lastMonths, myHospitalInsight, type HospitalGaps, type Insight,
} from './insight';

export const INSIGHT_TABS = ['booking', 'aftercare', 'myhospital'] as const;
type InsightTab = (typeof INSIGHT_TABS)[number];

const gapsOf = (h: Hospital): HospitalGaps => ({
  parking: h.parking == null && !h.parkingNote && h.parkingFee == null,
  languages: h.languages ?? ['ko'], // 마이 병원 화면과 같은 기본값
  hours: !h.hours?.some(Boolean),
  contact: !h.addr && !h.tel,
});

function useGaps(): HospitalGaps | null {
  const [gaps, setGaps] = useState<HospitalGaps | null>(null);
  useEffect(() => {
    let alive = true;
    const load = () => loadHospitalProfile(readStaffToken()).then((p) => { if (alive) setGaps(p?.hospital ? gapsOf(p.hospital) : null); });
    load();
    window.addEventListener(SAVED_EVENT, load); // 마이 병원에서 칸을 채우면 다음 후보로 바뀜
    return () => { alive = false; window.removeEventListener(SAVED_EVENT, load); };
  }, []);
  return gaps;
}

export default function InsightCard({ tab }: { tab: InsightTab }) {
  const preview = previewMode();
  const mo = lastMonths(todayKst());
  const q = (m: { from: string; to: string }) => `from=${m.from}&to=${m.to}`;
  const on = (need: boolean, path: string) => (need && !preview ? path : null);
  const needInflow = tab === 'booking' || tab === 'myhospital';
  const inflow = useAnalytics<InflowRes>(on(needInflow, `/tenant/analytics/inflow?${q(mo.now)}`));
  const inflowPrev = useAnalytics<InflowRes>(on(tab === 'booking', `/tenant/analytics/inflow?${q(mo.prev)}`));
  const booking = useAnalytics<BookingRes>(on(tab === 'booking', `/tenant/analytics/booking?${q(mo.now)}`));
  const bookingPrev = useAnalytics<BookingRes>(on(tab === 'booking', `/tenant/analytics/booking?${q(mo.prev)}`));
  const after = useAnalytics<AftercareRes>(on(tab === 'aftercare', `/tenant/analytics/aftercare?${q(mo.now)}`));
  const afterPrev = useAnalytics<AftercareRes>(on(tab === 'aftercare', `/tenant/analytics/aftercare?${q(mo.prev)}`));
  const liveGaps = useGaps();

  let insight: Insight | null = null;
  if (preview) {
    const s = INSIGHT_SAMPLE;
    insight = tab === 'booking' ? bookingInsight({ ...s, months: mo })
      : tab === 'aftercare' ? aftercareInsight({ ...s, months: mo })
      : myHospitalInsight({ ...s, months: mo });
  } else if (tab === 'booking' && inflow.data && inflowPrev.data && booking.data && bookingPrev.data) {
    insight = bookingInsight({
      topics: inflow.data.preVisitTopics, topicsPrev: inflowPrev.data.preVisitTopics,
      reply: booking.data.firstReply, replyPrevMin: bookingPrev.data.firstReply.medianMin, gaps: liveGaps, months: mo,
    });
  } else if (tab === 'aftercare' && after.data && afterPrev.data) {
    insight = aftercareInsight({ keywords: after.data.keywords, keywordsPrev: afterPrev.data.keywords, months: mo });
  } else if (tab === 'myhospital' && inflow.data) {
    insight = myHospitalInsight({ topics: inflow.data.preVisitTopics, languages: inflow.data.languages, gaps: liveGaps, months: mo });
  }
  if (!insight) return null;

  return (
    <section className="insight" aria-label={`지난달(${mo.now.label}) 한마디`}>
      <header className="insight-head">
        <Badge kind={preview ? 'example' : 'live'} />
        <h2>지난달({mo.now.label}) 한마디</h2>
      </header>
      <p className="insight-text">{insight.text}</p>
      <div className="insight-foot">
        {insight.action && (
          <button type="button" className="btn" onClick={() => goToField(insight.action!.field)}>{insight.action.label}</button>
        )}
        <span className="insight-evidence">{insight.evidence}</span>
      </div>
    </section>
  );
}
