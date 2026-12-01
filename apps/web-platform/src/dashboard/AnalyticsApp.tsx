import { useEffect, useState } from 'react';
import { Logo } from '../components/Logo';
import { Link, useNavigate } from 'react-router-dom';
import './analytics.css';
import { clearStaffToken, readStaffToken } from '../features/staff/staffSession';
import { loadHospitalProfile, type HospitalProfile } from './features/analytics/hospitalProfile';
import publicData from './data/dashboard-public.json';
import type { DeptKey, Mode, PublicData } from './features/analytics/types';
import { DEPT_LABEL } from './features/analytics/types';
import { SAMPLE_DISTRICT, SETUP_ITEMS } from './features/analytics/sample';
import HomeTab from './features/analytics/tabs/HomeTab';
import InflowTab from './features/analytics/tabs/InflowTab';
import BookingTab from './features/analytics/tabs/BookingTab';
import AftercareTab from './features/analytics/tabs/AftercareTab';
import ReceiptTab from './features/analytics/tabs/ReceiptTab';
import MyHospitalTab from './features/analytics/tabs/MyHospitalTab';
import InsightCard, { INSIGHT_TABS } from './features/analytics/InsightCard';

const TABS = [
  { key: 'home', label: '홈', q: '이번 달 어떤 단계의 성과가 좋아지거나 떨어졌는가?', C: HomeTab },
  { key: 'inflow', label: '유입·관심', q: '어디에 홍보하고, 어떤 언어와 진료항목의 설명을 보강할까?', C: InflowTab },
  { key: 'booking', label: '상담·예약', q: '어느 단계에서 환자를 놓치나?', C: BookingTab },
  { key: 'aftercare', label: '사후관리', q: '어떤 안내를 미리 제공하고, 어떤 응대 과정을 개선할까?', C: AftercareTab },
  { key: 'receipt', label: '진료·결제 확인', q: '방문 완료 후 실제 진료 금액·영수증을 등록 → 환자도 확인 → 메디대구가 체결 수수료 계산', C: ReceiptTab },
  { key: 'myhospital', label: '마이 병원', q: '환자에게 보이는 병원 정보를 직접 고치고, 회원 등급을 정해요', C: MyHospitalTab },
] as const;

const REJECT_LABEL: Record<string, string> = { no_registration: '등록번호 없음', not_in_registry: '등록 명단에 없음', info_mismatch: '정보 불일치', other: '기타' };

const tabFromHash = () => TABS.find((t) => `#${t.key}` === window.location.hash)?.key ?? 'home';

export default function App() {
  const data = publicData as PublicData;
  const navigate = useNavigate();
  const [tab, setTab] = useState<string>(tabFromHash);
  // 모드 토글은 없앰: 로그인하면 바로 운영 후 화면 (초기 모드 코드는 탭 안에 남아 있음)
  const mode: Mode = 'operating';
  // 진료과: 헤더 선택 대신 로그인한 병원의 진료과 중 통계가 있는 첫 번째 (없으면 피부과)
  const [dept, setDept] = useState<DeptKey>('dermatology');
  const [setup, setSetup] = useState(SETUP_ITEMS);
  // 헤더 병원 이름·구: 로그인한 계정의 병원 (/tenant/me + 병원 목록). 두 모드 모두, 못 불러오면 예시 이름
  const [profile, setProfile] = useState<HospitalProfile | null>(null);
  // 로그인했는데 병원 정보를 못 불러옴 → 예시 병원 이름 대신 안내 + 다시 시도 (11/30 검증 — 전엔 실제 숫자 위에 "예시 피부과의원"이 떴음)
  const [profileFailed, setProfileFailed] = useState(false);
  const [profileTry, setProfileTry] = useState(0);
  useEffect(() => {
    let alive = true;
    const token = readStaffToken();
    loadHospitalProfile(token).then((p) => {
      if (!alive) return;
      setProfile(p);
      setProfileFailed(!!token && !p);
      const d = p?.depts.find((x): x is DeptKey => x in DEPT_LABEL);
      if (d) setDept(d);
    });
    return () => { alive = false; };
  }, [profileTry]);
  const real = profile;

  useEffect(() => {
    const onHash = () => {
      setTab(tabFromHash());
      window.scrollTo(0, 0);
    };
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  const current = TABS.find((t) => t.key === tab) ?? TABS[0];
  const toggleSetup = (key: string) => setSetup((s) => s.map((x) => (x.key === key ? { ...x, done: !x.done } : x)));

  return (
    // 최상위 .hd 아래로만 이 화면 스타일이 적용됨 (analytics.css) — 환자 화면과 클래스 이름이 겹쳐도 섞이지 않게
    <div className="hd app">
      <header className="top">
        <div className="brand-wrap">
          <Link to="/dashboard" className="brand" aria-label="MediDaegu 병원"><Logo /><span className="brand-tag">병원</span></Link>
          {/* 캐치프레이즈 (환자 웹 헤더와 같은 문구, 병원 화면은 한국어) */}
          <p className="brand-tagline">대구 의료 예약의 시작, 메디대구.</p>
        </div>
        {profileFailed ? (
          <div className="hospital">
            <b>병원 정보를 불러오지 못했어요</b>
            <button type="button" className="btn-ghost" onClick={() => setProfileTry((n) => n + 1)}>다시 시도</button>
          </div>
        ) : <div className="hospital">
          <b>{real ? profile.name : `예시 ${DEPT_LABEL[dept]}의원`}</b>
          <span>{real ? `대구${profile.district ? ` ${profile.district}` : ''}${profile.demo ? ' · 가상 병원' : ''}` : `대구 ${SAMPLE_DISTRICT} · 가상 병원`}</span>
        </div>}
        <button type="button" className="btn-ghost" onClick={() => { clearStaffToken(); navigate('/login', { replace: true, state: { who: 'staff' } }); }}>로그아웃</button>
      </header>

      {/* 입점 승인 상태 (관리자 페이지, 11/30): 승인 전·반려·일시정지면 환자 상담 요청을 받지 않음 */}
      {profile && profile.status !== 'approved' && (
        <p className={`status-banner status-${profile.status}`} role="status">
          {profile.status === 'pending' && '입점 신청을 확인하고 있어요. 메디대구가 승인하면 환자 상담 요청을 받을 수 있어요 (보통 1~2일).'}
          {profile.status === 'rejected' && `입점 신청이 반려됐어요${profile.rejectReason ? ` (사유: ${REJECT_LABEL[profile.rejectReason] ?? profile.rejectReason})` : ''}. 내용을 고쳐 메디대구 팀에 문의해 주세요.`}
          {profile.status === 'suspended' && '지금은 일시정지 상태라 새 상담 요청을 받지 않아요. 메디대구 팀에 문의해 주세요.'}
        </p>
      )}

      <nav className="tabs">
        {TABS.map((t) => (
          <a key={t.key} href={`#${t.key}`} className={t.key === current.key ? 'is-active' : undefined}>{t.label}</a>
        ))}
      </nav>

      <main className="main">
        <div className="tab-head">
          <h1>{current.label}</h1>
          <p>{current.q}</p>
          {/* 지난달 한마디 (12/1): 탭 질문에 대한 답을 지난달 집계로 한 줄 — 상담·예약 · 사후관리 · 진료·결제 확인(회원 등급) · 마이 병원 */}
          {(INSIGHT_TABS as readonly string[]).includes(current.key) && <InsightCard key={current.key} tab={current.key as (typeof INSIGHT_TABS)[number]} />}
          <p className="legend">
            <span className="badge badge-live">실제</span> 우리 병원 DB 데이터
            <span className="badge badge-setup">설정</span> 병원이 채우는 것
            <span className="badge badge-public">공공</span> 대구 기준선 (실제 공공데이터)
            <span className="badge badge-example">예시</span> 가짜 운영 데이터
            <span className="badge badge-locked">집계 전</span> 데이터가 쌓이면 채워짐
          </p>
        </div>
        <current.C data={data} mode={mode} dept={dept} setup={setup} toggleSetup={toggleSetup} />
      </main>

      <footer className="foot">프로토타입 · 병원 이름과 운영 숫자는 가상 · 공공 카드는 출처의 실제 값 · 통계(분석 탭)는 기본·프리미엄 모두 사용</footer>
    </div>
  );
}
