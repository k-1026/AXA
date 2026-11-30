import { useEffect, useState } from 'react';
import type { TabProps } from './props';
import { BarList, Card, Locked, fmt, masked } from '../ui';
import { BUTTONS, CHANNELS, LANGUAGES, PRE_VISIT_QUESTIONS, SAMPLE_DISTRICT, TREATMENTS } from '../sample';
import { DEPT_LABEL } from '../types';
import { BUTTON, LANG, TOPIC, TRT } from '../bookingShared';
import { monthRange, previewMode, useAnalytics, type InflowRes } from '../analyticsApi';
import { loadHospitalProfile, type HospitalProfile } from '../hospitalProfile';
import { readStaffToken } from '../../../../features/staff/staffSession';
import { LANGUAGES as SITE_LANGUAGES } from '../../../../i18n';
import { PROMO_ERR, promoUrl, usePromoLinks } from '../promoLinks';
import { useStaffExpired } from '../useStaffExpired';

const CHANNEL_PRESETS = ['인스타그램', '블로그', '유치업체', '샤오홍슈', '카카오톡 채널'];

export default function InflowTab({ data, mode, dept }: TabProps) {
  const operating = mode === 'operating';
  const [links, setLinks] = useState<string[]>(['인스타그램']); // 미리보기(예시)용
  // 홍보 링크: 서버 저장 (11/30 B·C 묶음 — 저장만, 링크별 방문 집계는 추후)
  const promo = usePromoLinks(useStaffExpired());
  const [promoName, setPromoName] = useState('');
  const [promoMsg, setPromoMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const p = data.patients;
  const deptName = DEPT_LABEL[dept];
  const deptRow = dept === 'internal' ? '내과통합' : dept === 'dermatology' ? '피부과' : '안과';
  // 언어별 상담·예약, 진료항목별 상담: 이번 달 실제 값 (GET /tenant/analytics/inflow, 11/30). 경로·버튼·방문 전 질문·조회 수는 C 묶음까지 예시
  const preview = previewMode();
  const inflow = useAnalytics<InflowRes>(operating && !preview ? `/tenant/analytics/inflow?${monthRange()}` : null);
  const waiting = <p className="mini">{inflow.failed ? '서버에서 불러오지 못했어요' : '불러오는 중…'}</p>;
  // 우리 병원 페이지 미리보기: 로그인한 병원의 이름·구·대표사진 (11/30 — 전에는 로그인해도 "예시 ○○의원 · 수성구"). 미리보기 모드는 예시 그대로
  const [profile, setProfile] = useState<HospitalProfile | null>(null);
  useEffect(() => {
    if (preview) return;
    let alive = true;
    loadHospitalProfile(readStaffToken()).then((p) => { if (alive) setProfile(p); });
    return () => { alive = false; };
  }, [preview]);
  const photo = profile?.hospital?.photo;
  const promoRun = async (fn: () => Promise<void>, ok: string) => {
    try {
      await fn();
      setPromoMsg({ ok: true, text: ok });
    } catch (e) {
      const code = e instanceof Error ? e.message : '';
      setPromoMsg({ ok: false, text: PROMO_ERR[code] ?? '저장하지 못했어요' });
    }
  };
  const addPromo = (name: string) => promoRun(async () => { await promo.create(name.trim()); setPromoName(''); }, `'${name.trim()}' 링크를 만들었어요`);
  const copyPromo = (url: string) => {
    navigator.clipboard?.writeText(url).then(() => setPromoMsg({ ok: true, text: '주소를 복사했어요' }), () => setPromoMsg({ ok: false, text: '복사하지 못했어요. 주소를 직접 선택해 주세요' }));
  };
  const activeNames = (promo.list ?? []).filter((l) => !l.disabled_at).map((l) => l.name);
  const district = profile ? profile.district : SAMPLE_DISTRICT;

  return (
    <div className="grid">
      <Card title="환자에게 보이는 우리 병원 페이지" kind="setup">
        <div className="preview">
          <div className="preview-photo">{photo ? <img src={photo} alt="" /> : '대표사진 없음'}</div>
          <div>
            <b>{profile ? profile.name : `예시 ${deptName}의원`}</b>
            <span className="mini">대구{district ? ` ${district}` : ''} · {deptName}</span>
            <div className="preview-langs">
              {SITE_LANGUAGES.map((l) => <span key={l.code}>{l.label}</span>)}
            </div>
          </div>
        </div>
        <p className="note">{SITE_LANGUAGES.length}개 언어로 같은 형식이 보여요. 병원 소개·가격 안내를 채우면 여기에 반영돼요</p>
      </Card>

      <Card title="채널별 홍보 링크" kind="setup">
        {preview ? (
          <>
            <ul className="links">
              {links.map((l) => (
                <li key={l}><span>{l}</span><code>/hospitals/example?ch={encodeURIComponent(l)}</code></li>
              ))}
            </ul>
            <div className="chips">
              {CHANNEL_PRESETS.filter((c) => !links.includes(c)).map((c) => (
                <button type="button" key={c} className="chip-btn" onClick={() => setLinks([...links, c])}>+ {c}</button>
              ))}
            </div>
          </>
        ) : !promo.list ? (
          <p className="mini">{promo.failed ? '서버에서 불러오지 못했어요' : '불러오는 중…'}</p>
        ) : (
          <>
            {promo.list.length ? (
              <ul className="links">
                {promo.list.map((l) => {
                  const url = promoUrl(profile?.hospital?.id, l.code);
                  return (
                    <li key={l.id} className={l.disabled_at ? 'is-off' : undefined}>
                      <span>{l.name}{l.disabled_at && <small> · 꺼짐</small>}</span>
                      <code>{url}</code>
                      {!l.disabled_at && (
                        <span className="link-actions">
                          {/* 병원 id를 모르면 /hospitals/example 같은 없는 주소가 복사돼서 막음 (11/30 검증) */}
                          <button type="button" className="chip-btn" onClick={() => copyPromo(url)} disabled={!profile?.hospital?.id}
                            title={profile?.hospital?.id ? undefined : '병원 정보를 불러온 뒤 복사할 수 있어요'}>복사</button>
                          <button type="button" className="chip-btn" onClick={() => promoRun(() => promo.disable(l.id), `'${l.name}' 링크를 껐어요`)}>끄기</button>
                        </span>
                      )}
                    </li>
                  );
                })}
              </ul>
            ) : <p className="mini">아직 만든 링크가 없어요. 아래에서 채널을 골라 만들어 보세요</p>}
            <div className="chips">
              {CHANNEL_PRESETS.filter((c) => !activeNames.includes(c)).map((c) => (
                <button type="button" key={c} className="chip-btn" onClick={() => addPromo(c)}>+ {c}</button>
              ))}
            </div>
            <form className="link-new" onSubmit={(e) => { e.preventDefault(); if (promoName.trim()) addPromo(promoName); }}>
              <input value={promoName} maxLength={30} placeholder="직접 이름 붙이기 (예: 유치업체 B)" onChange={(e) => setPromoName(e.target.value)} />
              <button type="submit" className="chip-btn" disabled={!promoName.trim()}>만들기</button>
            </form>
            {promoMsg && <p className={promoMsg.ok ? 'mini' : 'mini is-bad'} role="status">{promoMsg.text}</p>}
          </>
        )}
        <p className="note">링크를 저장해 두고 채널에 붙여 쓰세요. 링크별 방문·상담·예약 집계는 다음 단계예요</p>
      </Card>

      {operating ? (
        <>
          <Card title="경로별 방문 → 상담 → 예약" kind="example" wide>
            <table className="tbl">
              <thead><tr><th>경로</th><th>방문</th><th>상담</th><th>예약</th><th>방문→예약</th></tr></thead>
              <tbody>
                {CHANNELS.map((c) => (
                  <tr key={c.name}>
                    <td>{c.name}</td><td>{fmt(c.visits)}</td><td>{c.consults}</td><td>{c.bookings}</td>
                    <td className={c.bookings / c.visits < 0.02 ? 'is-bad' : undefined}>{((c.bookings / c.visits) * 100).toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="note">인스타그램은 방문이 많은데 예약이 적어요 → 광고 내용과 병원 정보가 맞는지 확인</p>
          </Card>
          {preview ? (
            <>
              <Card title="언어별 상담·예약" kind="example">
                <table className="tbl">
                  <thead><tr><th>언어</th><th>상담</th><th>예약</th></tr></thead>
                  <tbody>
                    {LANGUAGES.map((l) => <tr key={l.name}><td>{l.name}</td><td>{masked(l.consults)}</td><td>{masked(l.bookings)}</td></tr>)}
                  </tbody>
                </table>
                <p className="note">베트남어 문의는 많은데 예약이 적어요 → 번역 안내·응대 가능 여부 점검. 5명 미만 칸은 숨김</p>
              </Card>
              <Card title="진료항목별 조회 → 상담" kind="example">
                <BarList items={TREATMENTS[dept].map((t) => ({ ...t, n: t.views }))} label={(t) => `조회 ${t.views} · 상담 ${t.consults}`} />
                <p className="note">조회는 많은데 상담이 적은 항목 → 비용·절차 설명 보강</p>
              </Card>
            </>
          ) : (
            <>
              <Card title="언어별 상담·예약" kind="live">
                {!inflow.data ? waiting : inflow.data.languages.length ? (
                  <table className="tbl">
                    <thead><tr><th>언어</th><th>상담</th><th>예약</th></tr></thead>
                    <tbody>
                      {inflow.data.languages.map((l) => (
                        <tr key={l.lang}><td>{LANG[l.lang] ?? l.lang}</td>
                          <td>{l.consults == null ? '5 미만' : fmt(l.consults)}</td><td>{l.bookings == null ? '5 미만' : fmt(l.bookings)}</td></tr>
                      ))}
                    </tbody>
                  </table>
                ) : <p className="mini">이번 달 상담 요청이 아직 없어요</p>}
                <p className="note">이번 달 · 예약 = 확정까지 간 요청 · 상담 5건 미만 언어는 숨김 (서버에서)</p>
              </Card>
              <Card title="진료항목별 조회 → 상담" kind="live">
                {!inflow.data ? waiting : inflow.data.treatments.length ? (
                  <BarList items={inflow.data.treatments.map((t) => ({ name: TRT[t.treatment] ?? t.treatment, n: t.views ?? t.consults, views: t.views, consults: t.consults }))}
                    label={(t) => (t.views == null ? `상담 ${fmt(t.consults)}` : `관심 ${fmt(t.views)} · 상담 ${fmt(t.consults)}`)} />
                ) : <p className="mini">이번 달 관심·상담이 아직 없어요</p>}
                <p className="note">
                  이번 달 · 관심 = 상담·예약 폼에서 진료항목을 고른 수 · 상담 = 그 항목으로 온 요청
                  {inflow.data?.suppressed.includes('treatments.views') && ' · 관심 수는 상세페이지 방문 30회부터 보여요'}
                </p>
              </Card>
            </>
          )}
          {preview ? (
            <>
              <Card title="상세페이지에서 누른 버튼" kind="example">
                <BarList items={BUTTONS} />
              </Card>
              <Card title="자주 묻는 방문 전 질문" kind="example">
                <ul className="qs">
                  {PRE_VISIT_QUESTIONS.map((q) => <li key={q.name}><b>{q.name}</b> <span>{q.n}건</span><em>→ {q.fix}</em></li>)}
                </ul>
              </Card>
            </>
          ) : (
            <>
              <Card title="상세페이지에서 누른 버튼" kind="live">
                {!inflow.data ? waiting : inflow.data.buttons == null ? (
                  <p className="mini">집계 전 · 이번 달 상세페이지 방문 30회부터 보여요</p>
                ) : inflow.data.buttons.length ? (
                  <BarList items={inflow.data.buttons.map((b) => ({ name: BUTTON[b.target] ?? b.target, n: b.n }))} />
                ) : <p className="mini">이번 달 누른 버튼이 아직 없어요</p>}
                <p className="note">이번 달 · 같은 방문자가 같은 날 같은 버튼을 여러 번 눌러도 1번</p>
              </Card>
              <Card title="자주 묻는 방문 전 질문" kind="live">
                {!inflow.data ? waiting : inflow.data.preVisitTopics.length ? (
                  <ul className="qs">
                    {inflow.data.preVisitTopics.map((q) => (
                      <li key={q.topic}><b>{TOPIC[q.topic]?.name ?? q.topic}</b> <span>{fmt(q.n)}건</span><em>→ {TOPIC[q.topic]?.fix ?? ''}</em></li>
                    ))}
                  </ul>
                ) : <p className="mini">이번 달 방문 전 질문이 아직 없어요</p>}
                <p className="note">이번 달 · 질문 글을 주제별로 자동 분류 (한 글에 주제가 여럿이면 모두 셈)</p>
              </Card>
            </>
          )}
        </>
      ) : (
        <>
          <Locked title="경로별 방문·상담·예약" when="홍보 링크로 첫 방문이 들어오면 채워져요" setup="위에서 홍보 링크 만들기" />
          <Locked title="언어·진료항목별 상담·예약, 누른 버튼, 방문 전 질문" when="방문·상담이 쌓이면 채워져요 (언어별 칸은 5명부터 공개)" />
        </>
      )}

      <Card title="대구에 오는 외국인환자 국적 (2025)" kind="public" source={p.source}>
        <BarList items={p.nationality2025.filter((n) => n.name !== '그 외 국가')} />
        <p className="mini">미국은 주한미군 등 거주자일 가능성 (팀 분석)</p>
      </Card>

      <Card title="대구 외국인환자 진료과 (2025)" kind="public" source={p.source}>
        <BarList items={p.departments2025.filter((d) => d.name !== '기타')} highlight={deptRow} />
      </Card>

      <Card title="성장 여지: 전국 증가율 vs 대구 점유율" kind="public" source={`${p.source} (팀 정리본)`}>
        <table className="tbl">
          <thead><tr><th>국적</th><th>전국 증가율 (24→25)</th><th>대구 점유율</th></tr></thead>
          <tbody>
            {[...p.growth].sort((a, b) => b.growth - a.growth).map((g) => (
              <tr key={g.name}><td>{g.name}</td><td>+{g.growth}%</td><td className={g.share < 1 ? 'is-bad' : undefined}>{g.share}%</td></tr>
            ))}
          </tbody>
        </table>
        <p className="note">전국에선 빠르게 느는데 대구 점유율이 1% 미만인 나라 → 그 언어 설명을 먼저 보강 (대구 전체 평균 1.0%)</p>
      </Card>

      <Card title={`대구 사는 외국인 ${fmt(data.residents.total)}명`} kind="public" source={data.residents.source}>
        <BarList items={data.residents.nationality.slice(0, 8)} />
      </Card>

      <Card title="외국인 방문자가 많은 구 (2025, 연인원)" kind="public" source={data.visitors.source}>
        <BarList items={data.visitors.byGu2025} highlight={district ?? undefined} label={(x) => `${Math.round(x.n / 10000)}만`} />
      </Card>

      <Card title="대구 '외국인 자주 찾는 병원'의 주요 시술" kind="public" source={data.favorite.source} wide>
        <ul className="fav">
          {data.favorite.hospitals.filter((h) => h.procedures.some(Boolean)).map((h) => (
            <li key={h.hospital}><b>{h.hospital}</b><span>{h.procedures.join(' · ')}</span></li>
          ))}
        </ul>
        <p className="note">메디컬코리아에서 외국인이 많이 본 대구 병원은 이 정도뿐이에요. 다국어 소개를 채우면 비교 우위가 돼요</p>
      </Card>
    </div>
  );
}
