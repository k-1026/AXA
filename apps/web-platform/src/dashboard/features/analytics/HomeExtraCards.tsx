// 홈 "요청 → 체결 → 방문" 옆 카드 2개 (운영 후 모드). 옛 /dashboard/legacy 통계 탭에서 가져와 새 디자인으로
// 방문자 수 = 병원 상세 페이지 하루 고유 방문자 (page_events, 11/27) — GET /tenant/analytics/series?daily=true
// 플랫폼 비중 = GET /tenant/analytics/share (11/30, 비율만 — 다른 병원 숫자·순위는 서버가 안 줌). 미리보기는 예시값 (sample.ts)
import { useEffect, useState } from 'react';
import { DEPT_LABEL, type DeptKey } from './types';
import { PLATFORM_SHARE } from './sample';
import { Card, fmt } from './ui';
import { staffGet } from './staffGet';
import { todayKst } from './bookingShared';
import { monthRange, previewMode, useAnalytics, type ShareRes } from './analyticsApi';

type Daily = { now: number[]; prev: number[] };
type SeriesRes = { buckets: { now: { views?: number }; prev: { views?: number } }[] };

// 방문자 수 — 이번 달(실선) vs 지난달(점선), 일별 꺾은선
export function VisitorsCard() {
  const [daily, setDaily] = useState<Daily | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const to = todayKst();
    staffGet(`/tenant/analytics/series?from=${to.slice(0, 8)}01&to=${to}&daily=true`, { first: false })
      .then((r) => {
        if (!r.ok) throw new Error(String(r.status));
        const b = (r.body as SeriesRes).buckets;
        setDaily({ now: b.map((x) => x.now.views ?? 0), prev: b.map((x) => x.prev.views ?? 0) });
      })
      .catch(() => setFailed(true));
  }, []);
  if (!daily) {
    return (
      <Card title="방문자 수 — 이번 달 vs 직전 같은 기간 (일별)" kind="live">
        <p className="mini">{failed ? '서버에서 불러오지 못했어요' : '불러오는 중…'}</p>
      </Card>
    );
  }
  const { now, prev } = daily;
  const W = 320, H = 150, L = 30, R = 8, T = 10, B = 22;
  const n = Math.max(now.length, prev.length);
  const top = Math.max(...now, ...prev, 1) * 1.1;
  const step = top > 40 ? 20 : top > 8 ? 4 : 2; // 눈금이 0·절반·끝 깔끔한 수가 되게
  const max = Math.ceil(top / step) * step;
  const px = (i: number) => L + (i * (W - L - R)) / Math.max(n - 1, 1);
  const py = (v: number) => T + (H - T - B) * (1 - v / max);
  const path = (vals: number[]) => vals.map((v, i) => `${i ? 'L' : 'M'}${px(i).toFixed(1)},${py(v).toFixed(1)}`).join(' ');
  const ticks = [0, max / 2, max];
  const days = [...new Set([0, Math.floor((n - 1) / 2), n - 1])]; // 월초(1~2일)에는 같은 날이 겹침 → 한 번만 (12/2 점검: key 중복 경고)
  const sum = (a: number[]) => a.reduce((x, y) => x + y, 0);
  return (
    <Card title="방문자 수 — 이번 달 vs 직전 같은 기간 (일별)" kind="live">
      <p className="trend-legend"><i className="lg-now" /> 이번 달 {fmt(sum(now))}명 <i className="lg-prev" /> 직전 같은 기간 {fmt(sum(prev))}명</p>
      <svg className="trend" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="일별 방문자 이번 달과 직전 같은 기간">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={L} x2={W - R} y1={py(t)} y2={py(t)} className="base" />
            <text x={L - 4} y={py(t) + 4} textAnchor="end" className="axis">{t}</text>
          </g>
        ))}
        <path d={path(prev)} className="prev" />
        <path d={path(now)} className="now" />
        {now.map((v, i) => <circle key={i} cx={px(i)} cy={py(v)} r={i === now.length - 1 ? 3.5 : 2} className="pt" />)}
        {days.map((d) => <text key={d} x={px(d)} y={H - 5} textAnchor={d === 0 ? 'start' : d === n - 1 ? 'end' : 'middle'} className="axis">{d + 1}일</text>)}
      </svg>
      <p className="mini">병원 상세 페이지를 연 사람을 하루 한 번씩 세요 (하루마다 바뀌는 무작위 값, 개인정보 저장 안 함)</p>
    </Card>
  );
}

// 메디대구 전체 이용자 중 우리 병원 (비율만)
export function PlatformShareCard({ dept }: { dept: DeptKey }) {
  const preview = previewMode();
  const share = useAnalytics<ShareRes>(preview ? null : `/tenant/analytics/share?${monthRange()}&dept=${dept}`);
  const d = share.data;
  const rows: { label: string; pct: number | null }[] = preview ? PLATFORM_SHARE
    : d ? [{ label: '병원 페이지 방문자 비중', pct: d.views }, { label: '상담 요청 비중', pct: d.requests }, { label: '같은 진료과 안에서 방문자 비중', pct: d.deptViews }]
    : [];
  const deptName = DEPT_LABEL[(d?.dept as DeptKey) ?? dept] ?? DEPT_LABEL[dept];
  return (
    <Card title="메디대구 전체 이용자 중 우리 병원" kind={preview ? 'example' : 'live'}>
      {!preview && !d ? <p className="mini">{share.failed ? '서버에서 불러오지 못했어요' : '불러오는 중…'}</p> : (
        <ul className="share">
          {rows.map((s) => {
            const label = s.label.replace('같은 진료과', `같은 진료과(${deptName})`);
            const width = s.pct == null ? 0 : preview ? Math.min(s.pct * 4, 100) : Math.min(s.pct, 100);
            return (
              <li key={s.label}>
                <span className="share-row"><span>{label}</span><b>{s.pct == null ? '집계 전' : `${s.pct}%`}</b></span>
                <span className="share-track"><span className="share-fill" style={{ width: `${width}%` }} /></span>
              </li>
            );
          })}
        </ul>
      )}
      <p className="mini">이번 달 · 전체 대비 비율만 보여요. 다른 병원의 순위·숫자는 보여주지 않아요 · {preview ? '막대 길이는 25% = 끝까지' : '막대 길이 = 비율 · 전체 방문 30회·요청 5건부터 보여요'}</p>
    </Card>
  );
}
