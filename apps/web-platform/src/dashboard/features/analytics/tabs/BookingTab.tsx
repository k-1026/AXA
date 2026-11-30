import { useState } from 'react';
import type { TabProps } from './props';
import { BarList, Card, Locked, won } from '../ui';
import { CANCEL_REASONS, FIRST_REPLY, PREFERRED_DAYS, REPEAT_CHANGES, SAMPLE_HOURS } from '../sample';
import BookingStatusTiles from '../BookingStatusTiles';
import BookingCalendar from '../BookingCalendar';
import BookingRequestList from '../BookingRequestList';
import ConsultChat from '../ConsultChat';
import { useStaffExpired } from '../useStaffExpired';
import { useAutoRefresh } from '../autoRefresh';
import { DEPT_LABEL } from '../types';
import { CANCEL_REASON, DAY_KO, REJECT } from '../bookingShared';
import { hm as hmShort, monthRange, previewMode, useAnalytics, type BookingRes } from '../analyticsApi';

const DAYS = ['월', '화', '수', '목', '금', '토', '일'];
const FAQ_TEMPLATE = [
  { q: '통역이 되나요?', a: '응대 가능 언어와 통역 연결 방법을 적어 주세요' },
  { q: '어떻게 결제하나요?', a: '카드·현금·해외 결제 수단' },
  { q: '병원 위치·주차', a: '가까운 지하철역 출구, 주차 가능 여부' },
  { q: '예상 진료비를 미리 알 수 있나요?', a: '유치의료기관은 예상 진료비를 서면으로 안내해야 해요 (의료해외진출법 제8조)' },
];
const hm = (min: number) => `${Math.floor(min / 60)}시간 ${min % 60}분`;

export default function BookingTab({ data, mode, dept }: TabProps) {
  const operating = mode === 'operating';
  const [slots, setSlots] = useState<boolean[]>([true, true, true, true, true, true, false]);
  const h = data.hours.byDept[dept];
  const pct = (n: number) => Math.round((n / h.known) * 100);
  const prices = data.prices.byDept[dept] ?? [];
  const deptName = DEPT_LABEL[dept];
  const onExpired = useStaffExpired();
  const [rev, setRev] = useState(0); // 캘린더·요청 목록·채팅 중 한 곳에서 처리하면 모두 다시 불러옴
  const changed = () => setRev((n) => n + 1);
  const live = rev + useAutoRefresh(); // + 30초마다·탭으로 돌아올 때 (환자가 보낸 새 요청이 바로 보이게)
  // 첫 답변·취소/거절 사유·희망 요일: 이번 달 실제 값 (GET /tenant/analytics/booking, 11/30). 미리보기는 예시값
  const preview = previewMode();
  const bk = useAnalytics<BookingRes>(operating ? `/tenant/analytics/booking?${monthRange()}` : null);
  const waiting = <p className="mini">{bk.failed ? '서버에서 불러오지 못했어요' : '불러오는 중…'}</p>;

  return (
    <div className="grid">
      {/* 예약 현황 (DB): 운영 후 모드에서만 맨 위 */}
      {operating && <BookingStatusTiles rev={live} onExpired={onExpired} />}

      {/* 예약 캘린더 (DB + 수기): 운영 후 모드에서만 */}
      {operating && <BookingCalendar rev={live} onExpired={onExpired} onChanged={changed} />}

      {/* 예약 가능 요일·자주 묻는 질문: 초기 모드에서만 (운영 후 모드에서는 뺌) */}
      {!operating && (
        <>
          <Card title="예약 가능 요일" kind="setup">
            <div className="days">
              {DAYS.map((d, i) => (
                <button type="button" key={d} className={slots[i] ? 'day is-on' : 'day'} aria-pressed={slots[i]}
                  onClick={() => setSlots(slots.map((v, j) => (j === i ? !v : v)))}>{d}</button>
              ))}
            </div>
            <p className="note">요일마다 받을 수 있는 시간대와 예약 수를 정하면 환자는 그 안에서만 신청해요</p>
          </Card>

          <Card title="자주 묻는 질문 기본 틀" kind="setup">
            <ul className="faq">
              {FAQ_TEMPLATE.map((f) => <li key={f.q}><b>{f.q}</b><span>{f.a}</span></li>)}
            </ul>
            <p className="note">KHIDI 다국어 서식집을 참고한 기본 질문. 답을 채우면 5개 언어로 보여요</p>
          </Card>
        </>
      )}

      {operating ? (
        <>
          {preview ? (
            <>
              <Card title="첫 답변 소요 시간" kind="example">
                <p className="big">{hm(FIRST_REPLY.medianMin)}<small> 중앙값</small></p>
                <p className="mini">지난달 {hm(FIRST_REPLY.prevMedianMin)} · 1시간 안에 답한 상담 {FIRST_REPLY.within1h}% · 상담 시간 밖 문의 {FIRST_REPLY.outsideHours}%</p>
                <p className="note">상담 가능 시간 기준으로 계산 (시간 밖 문의는 다음 상담 시작부터)</p>
              </Card>
              <Card title="예약 취소·변경 사유" kind="example">
                <BarList items={CANCEL_REASONS} />
                <p className="mini">변경을 2번 이상 요청한 예약 {REPEAT_CHANGES}건</p>
              </Card>
              <Card title="희망 요일과 확정률" kind="example">
                <BarList items={PREFERRED_DAYS.map((d) => ({ ...d, n: d.req }))} label={(d) => `${d.req}건 · 확정 ${Math.round((d.ok / d.req) * 100)}%`} />
                <p className="note">토요일에 신청이 몰리는데 확정률이 낮아요 → 토요일 예약 칸을 늘릴지 검토</p>
              </Card>
            </>
          ) : (
            <BookingInsights res={bk.data} waiting={waiting} />
          )}
        </>
      ) : (
        <>
          <Locked title="단계별 전환 (조회 → 상담 → 신청 → 확정 → 방문)" when="첫 상담이 들어오면 채워져요" />
          <Locked title="첫 답변 시간, 취소·변경 사유, 희망 요일·시간대" when="상담·예약이 쌓이면 채워져요" setup="상담 가능 시간·예약 가능 요일 설정" />
        </>
      )}

      {operating ? (
        <>
          {/* 운영 후: 공공 카드(진료시간·비급여 가격) 대신 요청 목록 · 상담 채팅 (DB) */}
          <BookingRequestList rev={live} onExpired={onExpired} onChanged={changed} />
          <ConsultChat rev={live} onExpired={onExpired} onChanged={changed} />
        </>
      ) : (
        <>
          <Card title={`대구 ${deptName} 진료시간 (진료시간 신고 ${h.known}곳 기준)`} kind="public" source={data.hours.source}>
            <table className="tbl">
              <thead><tr><th></th><th>대구 {deptName}</th><th>우리 병원</th></tr></thead>
              <tbody>
                <tr><td>평일 저녁 7시 이후</td><td>{pct(h.night)}%</td><td>{SAMPLE_HOURS.night ? '진료' : '–'}</td></tr>
                <tr><td>토요일</td><td>{pct(h.saturday)}%</td><td>{SAMPLE_HOURS.saturday ? '진료' : '–'}</td></tr>
                <tr><td>일요일</td><td>{pct(h.sunday)}%</td><td>{SAMPLE_HOURS.sunday ? '진료' : '–'}</td></tr>
              </tbody>
            </table>
            <p className="mini">대구 {deptName} {h.total}곳 중 진료시간이 공개된 곳은 {h.known}곳 ({Math.round((h.known / h.total) * 100)}%) · 우리 병원 칸은 예시</p>
          </Card>

          <Card title={`대구 ${deptName} 비급여 가격 분포`} kind="public" source={prices.length ? data.prices.source : undefined}>
            {prices.length ? (
              <table className="tbl">
                <thead><tr><th>항목</th><th>기관</th><th>최소</th><th>중앙</th><th>최대</th></tr></thead>
                <tbody>
                  {prices.slice(0, 5).map((p) => (
                    <tr key={p.item}><td>{p.item}</td><td>{p.count}</td><td>{won(p.min)}</td><td><b>{won(p.median)}</b></td><td>{won(p.max)}</td></tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="note">대구 {deptName} 항목은 공공 비급여 가격이 없어요 (의원급은 공개 의무 없음). 가격 범위를 직접 등록하면 환자 화면에 &ldquo;병원 고지 가격&rdquo;으로 보여요</p>
            )}
            <p className="mini">다른 병원과 1:1 비교는 하지 않고 대구 전체 분포만 보여줘요</p>
          </Card>
        </>
      )}
    </div>
  );
}

// 상담·예약 탭 실제 집계 카드 3개 (이번 달, 11/30). 카드 제목은 그대로 — 예약 현황 타일이 제목으로 카드를 찾아감 (goToCard)
function BookingInsights({ res, waiting }: { res: BookingRes | null; waiting: JSX.Element }) {
  const fr = res?.firstReply;
  const pctOk = (d: { req: number; ok: number }) => (d.req ? Math.round((d.ok / d.req) * 100) : 0);
  const top = res?.preferredDays.reduce((a, b) => (b.req > a.req ? b : a), res.preferredDays[0]);
  return (
    <>
      <Card title="첫 답변 소요 시간" kind="live">
        {!fr ? waiting : (
          <>
            <p className="big">{fr.medianMin != null ? hmShort(fr.medianMin) : '집계 전'}<small> 중앙값</small></p>
            <p className="mini">
              지난 기간 {fr.prevMedianMin != null ? hmShort(fr.prevMedianMin) : '—'} · 1시간 안에 답한 상담 {fr.within1h ?? '—'}%
              {' · '}진료시간 밖 문의 {fr.outsideHours ?? '—'}% · 답한 요청 {fr.n}건
            </p>
            <p className="note">이번 달 · 요청 → 첫 답장이나 확정·거절 등 첫 처리까지, 병원 진료시간(점심 제외) 기준 · 3건부터 보여요</p>
          </>
        )}
      </Card>
      <Card title="예약 취소·변경 사유" kind="live">
        {!res ? waiting : (
          <>
            {res.cancelReasons.length
              ? <BarList items={res.cancelReasons.map((r) => ({ name: CANCEL_REASON[r.reason] ?? r.reason, n: r.n }))} />
              : <p className="mini">이번 달 환자 취소가 없어요</p>}
            {res.rejectReasons.length > 0 && (
              <>
                <p className="mini">병원 거절 사유</p>
                <BarList items={res.rejectReasons.map((r) => ({ name: REJECT[r.reason] ?? '사유 없음', n: r.n }))} />
              </>
            )}
            <p className="mini">병원이 시간을 2번 이상 다시 제안한 예약 {res.repeatChanges}건</p>
          </>
        )}
      </Card>
      <Card title="희망 요일과 확정률" kind="live">
        {!res ? waiting : (
          <>
            <BarList items={res.preferredDays.map((d) => ({ ...d, name: DAY_KO[d.day] ?? d.day, n: d.req }))}
              label={(d) => `${d.req}건 · 확정 ${pctOk(d)}%`} />
            {top && top.req > 0 && <p className="note">{DAY_KO[top.day]}요일 희망이 가장 많아요 (확정 {pctOk(top)}%) · 첫 희망 일시 기준</p>}
          </>
        )}
      </Card>
    </>
  );
}
