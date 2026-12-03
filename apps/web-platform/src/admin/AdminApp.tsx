// 운영 관리자 페이지 (/admin, 11/30). 구성안: docs/admin/관리자페이지-구성안.md · 시안: docs/admin/admin-mockup.png
// 병원 대시보드(/dashboard)의 화면 틀(analytics.css의 .hd 상단바·카드·표)을 그대로 쓰고, 이 화면만의 모양은 admin.css
// 데이터는 전부 백엔드 관리자 API (backend/src/modules/admin) — 관리자 토큰으로만 열림
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Logo } from '../components/Logo';
import { api, ApiError } from '../components/api';
import { clearAdminToken, readAdminToken } from '../features/admin/adminSession';
import '../dashboard/analytics.css';
import './admin.css';

type Summary = {
  day: string;
  patients: { today: number; yesterday: number; week: number; total: number };
  hospitals: { today: number; yesterday: number; week: number; pending: number; approved: number };
  visitors: { today: number; yesterday: number; patient_logins: number; staff_logins: number };
};
type Settlement = {
  paid_count: number; paid_total: number; rate: number; fee: number; member_fee: number;
  member_due: number; total_due: number; cap: number; ratio: number | null; over_cap: boolean;
};
type Plan = 'basic' | 'premium';
type TenantRow = {
  id: string; hospital_id: number; name: string; district: string | null; type_name: string | null;
  registration_no: string | null; in_registry: boolean; is_demo: boolean; owner_email: string | null;
  status: 'pending' | 'approved' | 'rejected' | 'suspended'; reject_reason: string | null; requests_enabled: boolean;
  plan: Plan; requested_plan: Plan | null; plan_request: Plan | null; // plan_request = 병원이 보낸 등급 변경 요청 (12/2)
  premium_start: string | null; premium_end: string | null; premium_paid: boolean;
  created_at: string; reviewed_at: string | null; settlement: Settlement | null; flags: string[];
};
type Log = { action: string; detail: string | null; created_at: string };
type Detail = Settlement & { month: string; items: { request_no: string; paid_at: string; amount: number; fee: number }[] };

const REASONS: Record<string, string> = {
  no_registration: '등록번호 없음', not_in_registry: '등록 명단에 없음', info_mismatch: '정보 불일치', other: '기타',
};
const FLAG: Record<string, [string, string]> = {
  over_cap: ['상한 넘음', 'stop'], near_cap: ['상한 근접', 'wait'], expiring: ['만료 임박', 'wait'],
  expired: ['프리미엄 만료', 'stop'], unpaid: ['연회비 미확인', 'wait'], plan_request: ['등급 변경 요청', 'wait'],
};
const PLAN_LABEL: Record<Plan, string> = { basic: '기본', premium: '프리미엄' };
const ACTION_LABEL: Record<string, string> = { approve: '입점 승인', reject: '반려', update: '변경', memo: '메모' };

const won = (n: number) => `${Math.round(n).toLocaleString('ko-KR')}`;
const man = (n: number) => `${Math.round(n / 10_000).toLocaleString('ko-KR')}`;
const pct = (r: number | null) => (r == null ? '—' : `${(r * 100).toFixed(1)}%`);
const md = (iso: string) => {
  const d = new Date(iso);
  return `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
};
const diff = (a: number, b: number) => (a - b > 0 ? `▲ 어제보다 +${a - b}` : a - b < 0 ? `▼ 어제보다 ${a - b}` : '어제와 같음');
// 날짜 글자 그대로 1년 더함 (Date·toISOString은 시간대 때문에 하루 밀림). 2/29 → 2/28
const plusYear = (iso: string) => {
  const [y, m, d] = iso.split('-');
  return `${Number(y) + 1}-${m}-${m === '02' && d === '29' ? '28' : d}`;
};

export default function AdminApp() {
  const navigate = useNavigate();
  const token = readAdminToken();
  const [summary, setSummary] = useState<Summary | null>(null);
  const [rows, setRows] = useState<TenantRow[] | null>(null);
  const [month, setMonth] = useState('');
  const [error, setError] = useState<string | null>(null);

  const logout = useCallback(() => {
    clearAdminToken();
    navigate('/login', { replace: true });
  }, [navigate]);

  // 관리자 API. 401(토큰 만료·관리자 계정 꺼짐)·403이면 로그인 화면으로
  const call = useCallback(
    async <T,>(path: string, opts: { method?: 'GET' | 'POST' | 'PATCH'; body?: unknown } = {}): Promise<T> => {
      try {
        return await api<T>(path, { ...opts, token });
      } catch (e) {
        if (e instanceof ApiError && (e.status === 401 || e.status === 403)) logout();
        throw e;
      }
    },
    [token, logout],
  );

  const load = useCallback(async () => {
    try {
      const [s, t] = await Promise.all([call<Summary>('/admin/summary'), call<{ month: string; items: TenantRow[] }>('/admin/tenants')]);
      setSummary(s);
      setRows(t.items);
      setMonth(t.month);
      setError(null);
    } catch (e) {
      setError(e instanceof ApiError && e.code === 'network' ? '서버에 연결하지 못했어요. 백엔드가 켜져 있는지 확인해 주세요.' : '불러오지 못했어요.');
    }
  }, [call]);

  useEffect(() => {
    load();
  }, [load]);

  const pending = (rows ?? []).filter((r) => r.status === 'pending');
  const joined = (rows ?? []).filter((r) => r.status === 'approved' || r.status === 'suspended');

  return (
    <div className="hd app adm">
      <header className="top">
        <div className="brand-wrap">
          <span className="brand" aria-label="MediDaegu 관리자"><Logo /><span className="brand-tag adm-tag">관리자</span></span>
          <p className="brand-tagline">메디대구 운영 관리</p>
        </div>
        <div className="hospital">
          <b>운영 관리자</b>
          <span>{summary ? `${summary.day} 기준 (한국 시간)` : '불러오는 중…'}</span>
        </div>
        <button type="button" className="btn-ghost" onClick={load}>새로고침</button>
        <button type="button" className="btn-ghost" onClick={logout}>로그아웃</button>
      </header>

      <main className="main">
        <div className="tab-head">
          <h1>운영 현황</h1>
          <p>오늘 새로 들어온 회원과 접속, 입점 신청 승인, 병원 등급·수수료를 한 화면에서 관리해요.</p>
        </div>
        {error && <p className="adm-error" role="alert">{error}</p>}

        <section className="adm-kpis">
          <Kpi title="새로 가입한 환자" value={summary?.patients.today} unit="명 · 오늘"
            sub={summary && [`최근 7일 ${summary.patients.week}명`, `누적 ${summary.patients.total}명`]}
            trend={summary && diff(summary.patients.today, summary.patients.yesterday)} />
          <Kpi title="새로 가입한 병원" value={summary?.hospitals.today} unit="곳 · 오늘"
            sub={summary && [`최근 7일 ${summary.hospitals.week}곳`, `승인 대기 ${summary.hospitals.pending}곳`, `입점 ${summary.hospitals.approved}곳`]}
            trend={summary && diff(summary.hospitals.today, summary.hospitals.yesterday)} />
          <Kpi title="오늘 접속자" value={summary?.visitors.today} unit="명"
            sub={summary && [`환자 로그인 ${summary.visitors.patient_logins}`, `병원 직원 ${summary.visitors.staff_logins}`]}
            trend={summary && diff(summary.visitors.today, summary.visitors.yesterday)} />
        </section>

        <div className="adm-stack">
          <PendingCard rows={pending} loaded={rows !== null} call={call} reload={load} />
          <ManageCard rows={joined} month={month} loaded={rows !== null} call={call} reload={load} />
        </div>
      </main>
      <footer className="foot">메디대구 운영 관리자 · 수수료·회원비는 계산·기록만 (실제 결제·청구 기능 없음) · 금액은 요금안 v4 가정값</footer>
    </div>
  );
}

type Call = <T>(path: string, opts?: { method?: 'GET' | 'POST' | 'PATCH'; body?: unknown }) => Promise<T>;

function Kpi({ title, value, unit, sub, trend }: { title: string; value?: number; unit: string; sub?: string[] | null; trend?: string | null }) {
  return (
    <div className="card adm-mini">
      <div className="card-head"><h3>{title}</h3><span className="badge badge-live">실제</span></div>
      <div className="adm-num">{value ?? '–'}<small>{unit}</small></div>
      <div className="adm-sub">
        {sub?.map((s) => <span key={s}>{s}</span>)}
        {trend && <span className={trend.startsWith('▲') ? 'up' : trend.startsWith('▼') ? 'down' : undefined}>{trend}</span>}
      </div>
    </div>
  );
}

// ── 입점 신청 승인 ──
function PendingCard({ rows, loaded, call, reload }: { rows: TenantRow[]; loaded: boolean; call: Call; reload: () => void }) {
  const [rejecting, setRejecting] = useState<string | null>(null);
  const [reason, setReason] = useState('info_mismatch');
  const [plans, setPlans] = useState<Record<string, Plan>>({});
  const [busy, setBusy] = useState<string | null>(null);

  const act = async (id: string, path: string, body: unknown) => {
    setBusy(id);
    try {
      await call(`/admin/tenants/${id}/${path}`, { method: 'POST', body });
      setRejecting(null);
      reload();
    } catch {
      alert('처리하지 못했어요. 새로고침 후 다시 시도해 주세요.');
    } finally {
      setBusy(null);
    }
  };

  return (
    <section className="card card-wide">
      <div className="card-head"><h3>병원 입점 신청 — 승인 대기 {rows.length}곳</h3><span className="badge badge-live">실제</span></div>
      {!loaded ? <p className="muted">불러오는 중…</p> : rows.length === 0 ? <p className="adm-empty">승인을 기다리는 병원이 없어요.</p> : (
        <div className="adm-scroll">
          <table className="adm-t">
            <thead><tr><th>신청일</th><th>병원</th><th>유치의료기관 등록번호</th><th>등록 명단 대조</th><th>신청자</th><th>등급</th><th className="r">처리</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td>{md(r.created_at)}</td>
                  <td><b>{r.name}</b><div className="muted">{[r.district, r.type_name, r.is_demo ? '가상 병원' : null].filter(Boolean).join(' · ')}</div></td>
                  <td>{r.registration_no ?? '(없음)'}</td>
                  <td>{r.in_registry ? <span className="pill ok">✓ 등록 명단 일치</span> : <span className="pill wait">! 명단에 없음</span>}</td>
                  <td>{r.owner_email}<div className="muted">대표(owner)</div></td>
                  <td>
                    <select className="adm-s" value={plans[r.id] ?? r.requested_plan ?? 'basic'} onChange={(e) => setPlans({ ...plans, [r.id]: e.target.value as Plan })}>
                      <option value="basic">기본{r.requested_plan === 'basic' ? ' (희망)' : ''}</option>
                      <option value="premium">프리미엄{r.requested_plan === 'premium' ? ' (희망)' : ''}</option>
                    </select>
                  </td>
                  <td className="r">
                    {rejecting === r.id ? (
                      <span className="adm-inline">
                        <select className="adm-s" value={reason} onChange={(e) => setReason(e.target.value)}>
                          {Object.entries(REASONS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                        </select>
                        <button className="adm-btn warn" disabled={busy === r.id} onClick={() => act(r.id, 'reject', { reason })}>반려 확정</button>
                        <button className="adm-btn" onClick={() => setRejecting(null)}>취소</button>
                      </span>
                    ) : (
                      <span className="adm-inline">
                        <button className="adm-btn pri" disabled={busy === r.id} onClick={() => act(r.id, 'approve', { plan: plans[r.id] ?? r.requested_plan ?? 'basic' })}>승인</button>
                        <button className="adm-btn warn" onClick={() => setRejecting(r.id)}>반려</button>
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="card-source">승인하면 등록 유치의료기관은 환자 상담 요청을 받을 수 있어요. 승인 전에는 병원 대시보드에 '승인 대기 중'만 보여요 · 반려 사유는 병원 대시보드에 표시</p>
    </section>
  );
}

// ── 입점 병원 · 등급과 수수료 관리 ──
type Filter = 'all' | 'basic' | 'premium' | 'suspended' | 'check';

function ManageCard({ rows, month, loaded, call, reload }: { rows: TenantRow[]; month: string; loaded: boolean; call: Call; reload: () => void }) {
  const [filter, setFilter] = useState<Filter>('all');
  const [q, setQ] = useState('');
  const [open, setOpen] = useState<string | null>(null);
  // 병원이 보낸 등급 변경 요청: 수락하면 등급이 바뀌고(프리미엄은 오늘부터 1년·연회비 미확인), 거절하면 그대로 (12/2)
  const [deciding, setDeciding] = useState<string | null>(null);
  const decide = async (r: TenantRow, ok: boolean) => {
    if (!r.plan_request) return;
    if (ok && !window.confirm(`${r.name}: ${PLAN_LABEL[r.plan]} → ${PLAN_LABEL[r.plan_request]}(으)로 바꿀까요?
수수료율이 바뀌고, 프리미엄이면 오늘부터 1년으로 잡혀요.`)) return;
    setDeciding(r.id);
    try {
      await call(`/admin/tenants/${r.id}/plan-request/${ok ? 'approve' : 'reject'}`, { method: 'POST', body: {} });
      reload();
    } catch {
      alert('처리하지 못했어요. 새로고침 후 다시 시도해 주세요.');
    } finally {
      setDeciding(null);
    }
  };

  const check = (r: TenantRow) => r.flags.length > 0;
  const shown = useMemo(() => rows.filter((r) => {
    if (filter === 'basic' && r.plan !== 'basic') return false;
    if (filter === 'premium' && r.plan !== 'premium') return false;
    if (filter === 'suspended' && r.status !== 'suspended') return false;
    if (filter === 'check' && !check(r)) return false;
    const s = q.trim();
    return !s || r.name.includes(s) || (r.registration_no ?? '').includes(s);
  }), [rows, filter, q]);

  const sum = (k: keyof Settlement) => rows.reduce((a, r) => a + Number(r.settlement?.[k] ?? 0), 0);
  const premiumN = rows.filter((r) => r.plan === 'premium').length;
  const counts: Record<Filter, number> = {
    all: rows.length, basic: rows.length - premiumN, premium: premiumN,
    suspended: rows.filter((r) => r.status === 'suspended').length, check: rows.filter(check).length,
  };
  const FILTERS: [Filter, string][] = [['all', '전체'], ['basic', '기본'], ['premium', '프리미엄'], ['suspended', '일시정지'], ['check', '확인할 것']];
  const [y, m] = month ? month.split('-') : ['', ''];

  return (
    <section className="card card-wide">
      <div className="card-head"><h3>입점 병원 · 회원 등급과 수수료 관리{month ? ` (${y}년 ${Number(m)}월)` : ''}</h3><span className="badge badge-live">실제</span></div>
      <div className="adm-summary">
        <div className="kpi"><span className="kpi-label">입점 병원</span><span className="kpi-val">{rows.length}<small>곳</small></span><span className="muted">기본 {counts.basic} · 프리미엄 {premiumN}</span></div>
        <div className="kpi"><span className="kpi-label">이번 달 결제 확인 진료비</span><span className="kpi-val">{man(sum('paid_total'))}<small>만 원</small></span><span className="muted">방문 완료·결제 확인 {sum('paid_count')}건</span></div>
        <div className="kpi"><span className="kpi-label">이번 달 수수료 + 회원비 (청구 예정)</span><span className="kpi-val">{man(sum('total_due'))}<small>만 원</small></span><span className="muted">수수료 {man(sum('fee'))}만 · 회원비 {man(sum('member_due'))}만</span></div>
        <div className="kpi"><span className="kpi-label">확인할 것</span><span className={`kpi-val${counts.check ? ' bad' : ''}`}>{counts.check}<small>곳</small></span><span className="muted">상한·프리미엄 만료·연회비 미확인·등급 변경 요청</span></div>
      </div>
      <div className="adm-filters">
        {FILTERS.map(([k, label]) => (
          <button key={k} type="button" className={filter === k ? 'chip on' : 'chip'} onClick={() => setFilter(k)}>{label} {counts[k]}</button>
        ))}
        <input className="adm-search" placeholder="병원 이름·등록번호 검색" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      {!loaded ? <p className="muted">불러오는 중…</p> : shown.length === 0 ? <p className="adm-empty">{rows.length ? '조건에 맞는 병원이 없어요.' : '아직 입점한 병원이 없어요.'}</p> : (
        <div className="adm-scroll">
          <table className="adm-t">
            <thead><tr><th>병원</th><th>등급</th><th>프리미엄 기간</th><th>수수료율</th><th className="r">결제 확인 진료비</th><th className="r">수수료</th><th className="r">회원비(월)</th><th>상한 대비</th><th>상태</th><th className="r">관리</th></tr></thead>
            <tbody>
              {shown.map((r) => {
                const s = r.settlement;
                const width = s?.ratio != null ? Math.min(100, (s.ratio / s.cap) * 100) : 0;
                return [
                  <tr key={r.id} className={open === r.id ? 'open' : undefined}>
                    <td><b>{r.name}</b><div className="muted">{[r.district, r.type_name, r.reviewed_at ? `입점 ${md(r.reviewed_at).split(' ')[0]}` : null].filter(Boolean).join(' · ')}</div></td>
                    <td>
                      <span className={`pill ${r.plan === 'premium' ? 'prem' : 'basic'}`}>{PLAN_LABEL[r.plan]}</span>
                      {r.plan_request && (
                        <div className="adm-plan-req">
                          <span>→ {PLAN_LABEL[r.plan_request]} 요청</span>
                          <button className="adm-btn pri" disabled={deciding === r.id} onClick={() => decide(r, true)}>수락</button>
                          <button className="adm-btn" disabled={deciding === r.id} onClick={() => decide(r, false)}>거절</button>
                        </div>
                      )}
                    </td>
                    <td>{r.plan === 'premium' ? <>{r.premium_start ?? '?'} ~ {r.premium_end ?? '?'}<div className="muted">{r.premium_paid ? '연회비 결제 확인' : '연회비 미확인'}</div></> : <span className="muted">—</span>}</td>
                    <td>{s ? `${Math.round(s.rate * 100)}%` : '—'}</td>
                    <td className="r">{s ? won(s.paid_total) : '—'}</td>
                    <td className="r">{s ? won(s.fee) : '—'}</td>
                    <td className="r">{s ? won(s.member_fee) : '—'}</td>
                    <td>{s && <><span className={`adm-bar${s.over_cap ? ' hot' : ''}`}><i style={{ width: `${width}%` }} /></span>{pct(s.ratio)} / {Math.round(s.cap * 100)}%</>}</td>
                    <td>
                      {r.status === 'suspended' ? <span className="pill stop">일시정지</span> : r.flags.length === 0 ? <span className="pill ok">운영</span> : null}
                      {r.flags.map((f) => <span key={f} className={`pill ${FLAG[f]?.[1] ?? 'wait'}`}>{FLAG[f]?.[0] ?? f}</span>)}
                    </td>
                    <td className="r"><button className="adm-btn" onClick={() => setOpen(open === r.id ? null : r.id)}>{open === r.id ? '접기 ▲' : '관리 ▼'}</button></td>
                  </tr>,
                  open === r.id && (
                    <tr key={`${r.id}-d`} className="adm-detail"><td colSpan={10}><ManageDetail row={r} month={month} call={call} reload={reload} /></td></tr>
                  ),
                ];
              })}
            </tbody>
          </table>
        </div>
      )}
      <p className="card-source">수수료 = 병원이 '결제 확인'한 진료비 × 등급 요율(기본 13% / 프리미엄 8%, 요금안 v4 가정값) · 상한 대비 = (수수료 + 회원비) ÷ 결제 확인 진료비, 의원 30% · 병원 20% · 상급종합 15% — 넘으면 넘는 만큼 회원비에서 빼고, 결제 0건인 달 회원비는 받지 않음 · 실제 결제·청구는 하지 않고 계산·기록만</p>
    </section>
  );
}

function ManageDetail({ row, month, call, reload }: { row: TenantRow; month: string; call: Call; reload: () => void }) {
  const [plan, setPlan] = useState<Plan>(row.plan);
  const [start, setStart] = useState(row.premium_start ?? '');
  const [end, setEnd] = useState(row.premium_end ?? '');
  const [paid, setPaid] = useState(row.premium_paid);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [logs, setLogs] = useState<Log[]>([]);
  const [memo, setMemo] = useState('');
  const [showItems, setShowItems] = useState(false);
  const [busy, setBusy] = useState(false);
  // 저장 뒤 목록을 다시 불러오면 입력칸도 서버 값으로 (예: 프리미엄으로 바꾸면 서버가 정한 시작·만료일)
  useEffect(() => {
    setPlan(row.plan);
    setStart(row.premium_start ?? '');
    setEnd(row.premium_end ?? '');
    setPaid(row.premium_paid);
  }, [row.plan, row.premium_start, row.premium_end, row.premium_paid]);

  const loadSide = useCallback(() => {
    call<Detail>(`/admin/tenants/${row.id}/settlement${month ? `?month=${month}` : ''}`).then(setDetail).catch(() => {});
    call<Log[]>(`/admin/tenants/${row.id}/logs`).then(setLogs).catch(() => {});
  }, [call, row.id, month]);
  useEffect(() => loadSide(), [loadSide]);

  const patch = async (body: Record<string, unknown>) => {
    setBusy(true);
    try {
      await call(`/admin/tenants/${row.id}`, { method: 'PATCH', body });
      reload();
      loadSide();
    } catch (e) {
      alert(e instanceof ApiError && e.code === 'validation' ? '값을 확인해 주세요 (만료일이 시작일보다 빠르면 저장되지 않아요).' : '저장하지 못했어요.');
    } finally {
      setBusy(false);
    }
  };

  const save = () => {
    const body: Record<string, unknown> = {};
    if (plan !== row.plan) body.plan = plan;
    if (plan === 'premium') {
      if (start && start !== row.premium_start) body.premium_start = start;
      if (end && end !== row.premium_end) body.premium_end = end;
      if (paid !== row.premium_paid) body.premium_paid = paid;
    }
    if (Object.keys(body).length) patch(body);
  };

  const addMemo = async () => {
    if (!memo.trim()) return;
    await call(`/admin/tenants/${row.id}/memo`, { method: 'POST', body: { text: memo.trim() } }).catch(() => alert('메모를 저장하지 못했어요.'));
    setMemo('');
    loadSide();
  };

  return (
    <div className="adm-detail-grid">
      <div className="adm-box">
        <h4>등급·기간 바꾸기</h4>
        <div className="adm-row"><span>등급</span>
          <select className="adm-s" value={plan} onChange={(e) => setPlan(e.target.value as Plan)}>
            <option value="premium">프리미엄 (연 180만 원 + 8%)</option>
            <option value="basic">기본 (0원 + 13%)</option>
          </select>
        </div>
        {plan === 'premium' && (
          <>
            <div className="adm-row"><span>시작일</span><input type="date" className="adm-s" value={start} onChange={(e) => setStart(e.target.value)} /></div>
            <div className="adm-row"><span>만료일</span>
              <span className="adm-inline">
                <input type="date" className="adm-s" value={end} onChange={(e) => setEnd(e.target.value)} />
                <button className="adm-btn" disabled={!end} onClick={() => setEnd(plusYear(end))}>1년 연장</button>
              </span>
            </div>
            <div className="adm-row"><span>연회비</span>
              <label className="adm-inline"><input type="checkbox" checked={paid} onChange={(e) => setPaid(e.target.checked)} /> 결제 확인</label>
            </div>
          </>
        )}
        <div className="adm-row"><span>상태</span>
          {row.status === 'suspended'
            ? <button className="adm-btn" disabled={busy} onClick={() => patch({ status: 'approved' })}>운영 재개</button>
            : <button className="adm-btn warn" disabled={busy} onClick={() => confirm(`${row.name}을(를) 일시정지할까요? 새 상담 요청을 받지 않게 돼요.`) && patch({ status: 'suspended' })}>일시정지</button>}
        </div>
        <button className="adm-btn pri adm-save" disabled={busy} onClick={save}>변경 저장</button>
        <span className="note">바꾼 내용은 변경 이력에 남아요. 기본으로 바꾸면 수수료 13%가 이번 달 계산에 바로 적용돼요.</span>
      </div>

      <div className="adm-box">
        <h4>{month ? `${Number(month.split('-')[1])}월` : '이번 달'} 정산 내역</h4>
        {!detail ? <span className="muted">불러오는 중…</span> : (
          <>
            <div className="adm-row"><span>방문 완료·결제 확인</span><b>{detail.paid_count}건</b></div>
            <div className="adm-row"><span>진료비 합계</span><b>{won(detail.paid_total)}원</b></div>
            <div className="adm-row"><span>수수료 (× {Math.round(detail.rate * 100)}%)</span><b>{won(detail.fee)}원</b></div>
            <div className="adm-row"><span>회원비 (월 환산)</span><b>{won(detail.member_fee)}원</b></div>
            {detail.member_due !== detail.member_fee && <div className="adm-row"><span>회원비 조정 (상한·0건)</span><b>−{won(detail.member_fee - detail.member_due)}원</b></div>}
            <div className="adm-row"><span>청구 예정 합계</span><b>{won(detail.total_due)}원</b></div>
            <div className="adm-row"><span>상한 ({Math.round(detail.cap * 100)}%)</span><span className={detail.over_cap ? 'bad' : undefined}>{pct(detail.ratio)} {detail.over_cap ? '넘음' : detail.ratio != null ? '안 ✓' : ''}</span></div>
            {detail.items.length > 0 && <button className="adm-btn adm-left" onClick={() => setShowItems(!showItems)}>{showItems ? '건별 내역 접기' : '건별 내역 보기'}</button>}
            {showItems && (
              <table className="adm-t adm-mini-t">
                <thead><tr><th>예약번호</th><th>결제 확인</th><th className="r">진료비</th><th className="r">수수료</th></tr></thead>
                <tbody>{detail.items.map((i) => <tr key={i.request_no + i.paid_at}><td>{i.request_no}</td><td>{md(i.paid_at)}</td><td className="r">{won(i.amount)}</td><td className="r">{won(i.fee)}</td></tr>)}</tbody>
              </table>
            )}
          </>
        )}
      </div>

      <div className="adm-box">
        <h4>변경 이력 · 메모</h4>
        {logs.length === 0 ? <span className="muted">기록이 없어요.</span> : logs.map((l, i) => (
          <div key={i} className="muted">{md(l.created_at)} {ACTION_LABEL[l.action] ?? l.action}{l.detail ? ` — ${l.action === 'reject' ? REASONS[l.detail] ?? l.detail : l.detail}` : ''}</div>
        ))}
        <div className="adm-inline adm-memo">
          <input className="adm-search" placeholder="메모 남기기…" maxLength={500} value={memo} onChange={(e) => setMemo(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && addMemo()} />
          <button className="adm-btn" onClick={addMemo} disabled={!memo.trim()}>저장</button>
        </div>
      </div>
    </div>
  );
}
