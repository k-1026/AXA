// "마이 병원" 탭: 환자 병원 상세 페이지에 나가는 병원 정보를 병원이 직접 고치기 + 회원 등급 바꾸기
// - 병원 정보: 공공데이터(/data/hospitals.json) 값을 기본으로, 고친 값은 서버에 저장 (12/3, PATCH /tenant/me { hospital_info })
//   → 모든 환자 화면의 병원 목록·상세, 챗봇, 예약 가능 시간 검사에 반영 (전에는 이 브라우저에만 저장)
// - 응대·통역 언어도 같은 요청으로 저장 (12/2) → 병원 상세·언어 필터·챗봇
// - 회원 등급: membership.ts (진료·결제 확인 탭의 수수료율이 이 값을 따름)
import { useEffect, useState } from 'react';
import type { TabProps } from './props';
import { Card } from '../ui';
import { readStaffToken } from '../../../../features/staff/staffSession';
import type { HospitalInfo } from '../../../../features/hospital/overrides';
import { refreshPublicProfiles } from '../../../../features/hospital/languageSupport';
import type { Hospital } from '../../../../features/hospital/types';
import { loadHospitalProfile, refreshHospitalProfile, type HospitalProfile } from '../hospitalProfile';
import { TIERS, saveTier, tierFromServer, useTier, type Tier } from '../membership';
import { call } from '../bookingShared';
import { FIELD_EVENT, SAVED_EVENT, takePendingField } from '../insight';

const DAYS = ['월', '화', '수', '목', '금', '토', '일'];
const TIMES = Array.from({ length: 33 }, (_, i) => `${String(6 + Math.floor(i / 2)).padStart(2, '0')}:${i % 2 ? '30' : '00'}`); // 06:00~22:00
const LANGS: [string, string][] = [
  ['ko', '한국어'], ['en', '영어'], ['zh-CN', '중국어(간체)'], ['zh-TW', '중국어(번체)'], ['ja', '일본어'], ['vi', '베트남어'], ['ru', '러시아어'], ['mn', '몽골어'], ['th', '태국어'],
];
const RANGE = /^\d{2}:\d{2}~\d{2}:\d{2}$/;

type Form = {
  addr: string; tel: string; email: string; url: string; instagram: string;
  hours: ([string, string] | null)[]; lunchWeek: string; lunchSat: string; rcvWeek: string; rcvSat: string; holidayClosed: boolean;
  parking: string; parkingFee: '' | 'yes' | 'no'; parkingNote: string; languages: string[]; interpret: string[];
};

const toForm = (h: Hospital, p?: HospitalProfile): Form => ({
  addr: h.addr ?? '', tel: h.tel ?? '', email: h.email ?? '', url: h.url ?? '', instagram: h.instagram ?? '',
  hours: Array.from({ length: 7 }, (_, i) => h.hours?.[i] ?? null),
  lunchWeek: h.lunchWeek ?? '', lunchSat: h.lunchSat ?? '', rcvWeek: h.rcvWeek ?? '', rcvSat: h.rcvSat ?? '',
  holidayClosed: h.holiday === 'closed',
  parking: h.parking != null ? String(h.parking) : '', parkingFee: h.parkingFee == null ? '' : h.parkingFee ? 'yes' : 'no',
  parkingNote: h.parkingNote ?? '',
  // 직접 응대·통역 지원 언어는 서버 값 (아직 입력 전이면 한국어)
  languages: p?.directLanguages ?? ['ko'], interpret: p?.interpretLanguages ?? [],
});

function check(f: Form): string {
  if (!f.addr.trim()) return '주소를 입력해 주세요';
  if (f.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email)) return '이메일 형식을 확인해 주세요';
  for (const [k, v] of [['홈페이지', f.url], ['SNS', f.instagram]] as const) if (v && !/^https?:\/\//.test(v)) return `${k} 주소는 http:// 또는 https:// 로 시작해야 해요`;
  for (const [k, v] of [['평일 점심시간', f.lunchWeek], ['토요일 점심시간', f.lunchSat]] as const) if (v && !RANGE.test(v)) return `${k}은 "13:00~14:00"처럼 써 주세요`;
  if (f.hours.some((x) => x && x[0] >= x[1])) return '진료 시작 시간이 끝나는 시간보다 늦은 요일이 있어요';
  if (f.parking && !(Number(f.parking) >= 0)) return '주차 대수는 숫자로 써 주세요';
  if (!f.languages.length) return '직접 응대 언어를 하나 이상 골라 주세요';
  return '';
}

// 서버로 보내는 묶음 (backend HospitalInfo). 일요일 휴진 여부는 hours[6]로 정해짐
const toInfo = (f: Form): HospitalInfo => ({
  addr: f.addr.trim(), tel: f.tel.trim(), email: f.email.trim(), url: f.url.trim(), instagram: f.instagram.trim(),
  hours: f.hours, lunch_week: f.lunchWeek.trim(), lunch_sat: f.lunchSat.trim(), rcv_week: f.rcvWeek.trim(), rcv_sat: f.rcvSat.trim(),
  holiday_closed: f.holidayClosed,
  parking: f.parking === '' ? null : Number(f.parking), parking_fee: f.parkingFee === '' ? null : f.parkingFee === 'yes',
  parking_note: f.parkingNote.trim(),
});

export default function MyHospitalTab(_: TabProps) {
  const [profile, setProfile] = useState<HospitalProfile | null>(null);
  const [form, setForm] = useState<Form | null>(null);
  const [state, setState] = useState<'loading' | 'ok' | 'none'>('loading');
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const load = () => {
    loadHospitalProfile(readStaffToken()).then((p) => {
      setProfile(p);
      if (p?.hospital) { setForm(toForm(p.hospital, p)); setState('ok'); } else setState('none');
    });
  };
  useEffect(load, []);

  // 지난달 한마디의 바로가기 (insight.ts goToField): 칸 묶음으로 스크롤 + 첫 입력에 포커스 + 잠깐 강조
  const loaded = !!form;
  useEffect(() => {
    if (!loaded) return;
    const focus = () => {
      const f = takePendingField();
      const box = f && document.getElementById(`mh-${f}`);
      if (!box) return;
      box.scrollIntoView({ behavior: 'smooth', block: 'center' });
      box.querySelector<HTMLElement>('input, select')?.focus({ preventScroll: true });
      box.classList.add('is-target');
      window.setTimeout(() => box.classList.remove('is-target'), 1800);
    };
    focus();
    window.addEventListener(FIELD_EVENT, focus);
    return () => window.removeEventListener(FIELD_EVENT, focus);
  }, [loaded]);

  const set = <K extends keyof Form>(k: K, v: Form[K]) => setForm((f) => (f ? { ...f, [k]: v } : f));
  const setDay = (i: number, v: [string, string] | null) => setForm((f) => (f ? { ...f, hours: f.hours.map((x, j) => (j === i ? v : x)) } : f));

  // 한 언어는 직접 응대·통역 지원 중 한쪽에만
  const toggleLang = (k: 'languages' | 'interpret', code: string, on: boolean) => setForm((f) => {
    if (!f) return f;
    const other = k === 'languages' ? 'interpret' : 'languages';
    return { ...f, [k]: on ? [...f[k], code] : f[k].filter((x) => x !== code), [other]: on ? f[other].filter((x) => x !== code) : f[other] };
  });

  const [busy, setBusy] = useState(false);
  // 저장·되돌리기 뒤: 헤더·대기 시간 계산·같은 탭의 환자 화면이 새 값을 다시 받게
  const after = (text: string) => {
    refreshHospitalProfile();
    refreshPublicProfiles();
    setMsg({ ok: true, text });
    load();
    window.dispatchEvent(new Event(SAVED_EVENT));
  };
  const send = async (body: object, done: string, fail: string) => {
    setBusy(true);
    try {
      await call('/tenant/me', { method: 'PATCH', body: JSON.stringify(body) });
      after(done);
    } catch (e) {
      setMsg({ ok: false, text: (e as Error).message === '422' || (e as Error).message === 'validation' ? '입력한 값의 형식을 확인해 주세요' : fail });
    } finally {
      setBusy(false);
    }
  };
  const save = () => {
    if (!form || !profile?.hospital) return;
    const err = check(form);
    if (err) return setMsg({ ok: false, text: err });
    // 병원 정보 + 응대·통역 언어를 한 번에 서버에 저장
    void send({ hospital_info: toInfo(form), direct_languages: form.languages, interpret_languages: form.interpret },
      '저장했어요. 환자 화면의 병원 정보와 챗봇, 예약 가능 시간에 반영돼요', '서버에 저장하지 못했어요. 잠시 뒤 다시 저장해 주세요');
  };
  const reset = () => {
    if (!profile?.hospital || !window.confirm('병원이 고친 정보를 모두 지우고 공공데이터 원래 값으로 돌릴까요? (응대·통역 언어는 그대로예요)')) return;
    void send({ hospital_info: null }, '공공데이터 원래 값으로 돌렸어요', '되돌리지 못했어요. 잠시 뒤 다시 시도해 주세요');
  };

  return (
    <div className="grid">
      {state === 'loading' && <Card title="병원 정보" kind="setup"><p className="mini">불러오는 중…</p></Card>}
      {state === 'none' && <Card title="병원 정보" kind="setup"><p className="note">이 계정의 병원을 병원 목록에서 찾지 못했어요. 다시 로그인해 보거나 운영자에게 문의해 주세요.</p></Card>}

      {form && profile?.hospital && (
        <>
          <section className="card card-wide">
            <header className="card-head">
              <span className="badge badge-setup">설정</span>
              <h3>병원 정보 (환자 병원 상세 페이지에 보여요)</h3>
              <a className="btn-ghost" href={`/hospitals/${encodeURIComponent(profile.hospital.id)}`} target="_blank" rel="noopener noreferrer">환자 화면에서 보기 ↗</a>
            </header>
            <p className="mini">{profile.name} · 공공데이터(심평원) 값을 기본으로 보여 줘요. 고친 칸은 환자 화면에 &ldquo;병원이 직접 수정한 정보 포함&rdquo;으로 표시돼요</p>

            <div className="mh-sections">
              <fieldset className="mh-box" id="mh-contact">
                <legend>연락처·주소</legend>
                <div className="form-grid">
                  <label className="span2"><span>주소</span><input value={form.addr} onChange={(e) => set('addr', e.target.value)} maxLength={200} /></label>
                  <label><span>전화번호</span><input value={form.tel} onChange={(e) => set('tel', e.target.value)} placeholder="053-000-0000" maxLength={30} /></label>
                  <label><span>이메일</span><input type="email" value={form.email} onChange={(e) => set('email', e.target.value)} placeholder="contact@example.com" maxLength={100} /></label>
                  <label className="span2"><span>병원 홈페이지</span><input value={form.url} onChange={(e) => set('url', e.target.value)} placeholder="https://" maxLength={300} /></label>
                  <label className="span2"><span>SNS (인스타그램 등)</span><input value={form.instagram} onChange={(e) => set('instagram', e.target.value)} placeholder="https://instagram.com/…" maxLength={300} /></label>
                </div>
              </fieldset>

              <fieldset className="mh-box" id="mh-languages">
                <legend>진료·상담 언어</legend>
                {([['languages', '직접 응대 (직원이 그 언어로 바로 대화)'], ['interpret', '통역 지원 (통역사·통역 서비스로 연결)']] as const).map(([k, label]) => (
                  <div key={k} className="mh-lang-group">
                    <b className="mini">{label}</b>
                    <div className="mh-langs">
                      {LANGS.filter(([code]) => k === 'languages' || code !== 'ko').map(([code, name]) => (
                        <label key={code} className={`mh-chip${form[k].includes(code) ? ' is-on' : ''}`}>
                          <input type="checkbox" checked={form[k].includes(code)} onChange={(e) => toggleLang(k, code, e.target.checked)} />
                          {name}
                        </label>
                      ))}
                    </div>
                  </div>
                ))}
                <p className="mini">저장하면 환자 병원 상세·언어 필터·챗봇에 나와요. 한 언어는 한쪽에만 고를 수 있어요</p>
              </fieldset>

              <fieldset className="mh-box mh-wide" id="mh-hours">
                <legend>진료시간</legend>
                <div className="mh-hours">
                  {DAYS.map((d, i) => {
                    const v = form.hours[i];
                    return (
                      <div key={d} className={`mh-day${v ? '' : ' is-off'}`}>
                        <b className={i >= 5 ? 'is-weekend' : undefined}>{d}</b>
                        <label className="mh-toggle"><input type="checkbox" checked={!!v} onChange={(e) => setDay(i, e.target.checked ? ['09:00', '18:00'] : null)} /> 진료</label>
                        {v ? (
                          <span className="mh-times">
                            <select value={v[0]} onChange={(e) => setDay(i, [e.target.value, v[1]])} aria-label={`${d} 시작`}>{TIMES.map((x) => <option key={x}>{x}</option>)}</select>
                            <span>~</span>
                            <select value={v[1]} onChange={(e) => setDay(i, [v[0], e.target.value])} aria-label={`${d} 끝`}>{TIMES.map((x) => <option key={x}>{x}</option>)}</select>
                          </span>
                        ) : <span className="mini">휴진</span>}
                      </div>
                    );
                  })}
                </div>
                <div className="form-grid mh-grid4">
                  <label><span>평일 점심시간</span><input value={form.lunchWeek} onChange={(e) => set('lunchWeek', e.target.value)} placeholder="13:00~14:00" /></label>
                  <label><span>토요일 점심시간</span><input value={form.lunchSat} onChange={(e) => set('lunchSat', e.target.value)} placeholder="없으면 비워 두기" /></label>
                  <label><span>평일 접수 마감</span><input value={form.rcvWeek} onChange={(e) => set('rcvWeek', e.target.value)} placeholder="예: 18:30" /></label>
                  <label><span>토요일 접수 마감</span><input value={form.rcvSat} onChange={(e) => set('rcvSat', e.target.value)} placeholder="예: 14:30" /></label>
                </div>
                <label className="mh-toggle"><input type="checkbox" checked={form.holidayClosed} onChange={(e) => set('holidayClosed', e.target.checked)} /> 공휴일 휴진</label>
                <p className="mini">진료시간은 환자의 예약 가능 시간, 챗봇 안내, 상담 채팅의 대기 시간(진료시간 기준) 계산에 쓰여요</p>
              </fieldset>

              <fieldset className="mh-box" id="mh-parking">
                <legend>주차</legend>
                <div className="form-grid">
                  <label><span>주차 가능 대수</span><input inputMode="numeric" value={form.parking} onChange={(e) => set('parking', e.target.value.replace(/[^\d]/g, ''))} placeholder="예: 10" /></label>
                  <label><span>주차 요금</span>
                    <select value={form.parkingFee} onChange={(e) => set('parkingFee', e.target.value as Form['parkingFee'])}>
                      <option value="">모름·안내 안 함</option><option value="no">무료</option><option value="yes">유료</option>
                    </select>
                  </label>
                  <label className="span2"><span>주차 안내</span><input value={form.parkingNote} onChange={(e) => set('parkingNote', e.target.value)} placeholder="예: 건물 지하 2시간 무료, 진료 후 데스크에서 등록" maxLength={120} /></label>
                </div>
              </fieldset>
            </div>

            {msg && <p className={msg.ok ? 'dlg-toast' : 'dlg-err'} role="status">{msg.text}</p>}
            <div className="day-acts">
              {profile.hospital.edited && <button type="button" className="btn-ghost is-danger" onClick={reset} disabled={busy}>공공데이터 값으로 되돌리기</button>}
              <span style={{ flex: 1 }} />
              <button type="button" className="btn-ghost" onClick={() => { setForm(toForm(profile.hospital!, profile)); setMsg(null); }}>고친 것 취소</button>
              <button type="button" className="btn mh-save" onClick={save} disabled={busy}>{busy ? '저장 중…' : '저장'}</button>
            </div>
          </section>
        </>
      )}

      <MembershipCard />
    </div>
  );
}

// 회원제 (요금안 v4)
// - 로그인한 병원: 등급은 서버 값. 다른 등급을 고르고 [변경 요청 보내기] → 메디대구 관리자가 수락하면 바뀜 (12/2, POST /tenant/me/plan-request)
//   요청 중에는 "요청 중" 표시 + [요청 취소], 끝나면 결과(수락·거절)를 한 줄로
// - 로그인 없는 미리보기: 이 브라우저에서만 바꿔 봄 (예전 그대로)
type PlanMe = { plan: Tier; plan_request: Tier | null; plan_request_result: 'approved' | 'rejected' | null };

function MembershipCard() {
  const tier = useTier();
  const fixed = tierFromServer();
  const [me, setMe] = useState<PlanMe | null>(null);
  const [pick, setPick] = useState<Tier>(tier);
  const [done, setDone] = useState('');
  const [busy, setBusy] = useState(false);
  const now: Tier = fixed && me ? me.plan : tier; // 지금 등급
  const asked = fixed ? me?.plan_request ?? null : null; // 대기 중인 요청
  useEffect(() => setPick(asked ?? now), [now, asked]);
  useEffect(() => {
    if (!fixed) return;
    let alive = true;
    call<PlanMe>('/tenant/me').then((r) => { if (alive) setMe(r); }).catch(() => {});
    return () => { alive = false; };
  }, [fixed]);

  const rateLine = (a: Tier, b: Tier) => `수수료율 ${Math.round(TIERS[a].rate * 100)}% → ${Math.round(TIERS[b].rate * 100)}%`;
  const change = () => {
    if (pick === now) return;
    if (!window.confirm(`${TIERS[pick].name}(으)로 바꿀까요?
${rateLine(now, pick)}로 바뀌어요 (진료·결제 확인 탭에 바로 반영)`)) return;
    saveTier(pick);
    setDone(`${TIERS[pick].name}(으)로 바꿨어요 (이 브라우저에 저장 · 미리보기)`);
  };
  const send = async (method: 'POST' | 'DELETE') => {
    if (method === 'POST' && (pick === now
      || !window.confirm(`${TIERS[pick].name}(으)로 변경을 요청할까요?
메디대구 운영팀이 수락하면 ${rateLine(now, pick)}로 바뀌어요. 그때까지는 지금 등급 그대로예요.`))) return;
    setBusy(true);
    setDone('');
    try {
      const r = await call<PlanMe>('/tenant/me/plan-request', method === 'POST' ? { method, body: JSON.stringify({ plan: pick }) } : { method });
      setMe(r);
      setDone(method === 'POST' ? `${TIERS[pick].name}(으)로 변경을 요청했어요. 수락되면 바뀌어요` : '요청을 취소했어요');
    } catch {
      setDone('요청을 보내지 못했어요. 잠시 뒤 다시 시도해 주세요');
    } finally {
      setBusy(false);
    }
  };
  return (
    <section className="card card-wide">
      <header className="card-head">
        <span className="badge badge-setup">설정</span>
        <h3>회원제</h3>
        <span className="mini">지금: <b>{TIERS[now].name}</b>{asked && <> · <b>{TIERS[asked].name}</b>(으)로 변경 요청 중</>}</span>
      </header>
      <div className="mh-plans" role="radiogroup" aria-label="회원 등급">
        {(Object.keys(TIERS) as Tier[]).map((t) => (
          <label key={t} className={`mh-plan${pick === t ? ' is-on' : ''}`}>
            <input type="radio" name="tier" checked={pick === t} disabled={busy || !!asked} onChange={() => setPick(t)} />
            <span className="mh-plan-top"><b>{TIERS[t].name}</b>{now === t && <span className="badge badge-live">사용 중</span>}{asked === t && <span className="badge badge-setup">요청 중</span>}</span>
            <span className="mh-plan-rate">수수료 {Math.round(TIERS[t].rate * 100)}%</span>
            <span className="mini">{TIERS[t].desc}</span>
          </label>
        ))}
      </div>
      <p className="mini">기능은 두 등급이 같아요 (상담·예약·사후관리·통계 모두). 방문이 많은 병원(월 4건 이상)은 프리미엄이 유리해요 · 수수료는 고시 상한(의원 30%) 안 · 금액은 가정값</p>
      {fixed && !asked && !done && me?.plan_request_result && (
        <p className="mini">{me.plan_request_result === 'approved' ? '지난 등급 변경 요청이 수락됐어요.' : '지난 등급 변경 요청은 수락되지 않았어요. 궁금한 점은 메디대구 운영팀에 문의해 주세요.'}</p>
      )}
      {done && <p className="dlg-toast" role="status">{done}</p>}
      <div className="day-acts">
        {!fixed ? <button type="button" className="btn mh-save" onClick={change} disabled={pick === now}>이 등급으로 바꾸기</button>
          : asked ? <button type="button" className="btn-ghost" onClick={() => send('DELETE')} disabled={busy}>요청 취소</button>
          : <button type="button" className="btn mh-save" onClick={() => send('POST')} disabled={busy || !me || pick === now}>변경 요청 보내기</button>}
      </div>
      {fixed && <p className="mini">등급은 메디대구에 등록된 값이에요 (정산에 쓰는 값과 같음). 변경은 요청을 보내면 운영팀이 확인한 뒤 바뀌어요.</p>}
    </section>
  );
}
