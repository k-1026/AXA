import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import i18n, { LANGUAGES } from '../i18n';
import { api, ApiError, setUnauthorizedHandler } from './api';
import { accountKeyOf, removeAccountData, resetAccountMemory, setCurrentAccount, type AccountKey } from './account';
import { readSessionSetting, readSetting, removeSetting, writeSessionSetting, writeSetting } from './storage';
import { disablePush } from '../features/notifications/webPush';
import { saveAdminToken, tokenRole } from '../features/admin/adminSession';
import { withoutBlankNationality, type Residency, type ResidencyAnswers } from '../features/residency/ResidencyQuestions';

// 로그인 상태
// - 실제 회원: 백엔드 회원가입·로그인. 토큰은 이 브라우저(localStorage)에 두고, 로그아웃하면 서버 세션도 끝냄
// - 데모 계정: 발표·화면 확인용. 이 탭에서만 유지 (sessionStorage), 예시 데이터를 보여준다
export interface User {
  id?: string; // 실제 회원의 서버 id (계정별 데이터를 나누는 데 씀). 데모는 없음
  name: string;
  demo: boolean; // true면 예시 데이터를 보여준다
  email?: string;
  // 체류 형태 (결정 28): null이면 아직 안 답함 → 첫 예약 요청 때 물음. resident면 정보 열람만
  residency?: Residency | null;
  lang?: string; // 계정 언어 (preferred_lang). 화면 언어를 바꾸면 같이 저장
}

export interface SignupInput {
  email: string;
  password: string;
  display_name: string | null;
  preferred_lang: string;
  timezone: string;
  age14_confirmed: boolean;
  consents: { kind: 'terms' | 'privacy'; version: string }[];
  residency: ResidencyAnswers;
}

interface Me {
  id: string;
  email: string;
  display_name: string | null;
  preferred_lang: string;
  residency?: Residency | null;
}

const DEMO_KEY = 'demoLogin';
const TOKEN_KEY = 'token';
const DEMO_USER: User = { name: 'Emma', demo: true };

function toUser(me: Me): User {
  return { id: me.id, name: me.display_name || me.email.split('@')[0], demo: false, email: me.email, residency: me.residency ?? null, lang: me.preferred_lang };
}

const AuthContext = createContext<{
  user: User | null;
  account: AccountKey; // 계정별 데이터의 열쇠 ('guest' | 'demo' | 'user:<id>')
  token: string | null; // 실제 회원의 API 토큰 (데모·비로그인은 null)
  ready: boolean; // 저장된 토큰 확인이 끝났는지
  loginDemo: () => void;
  login: (email: string, password: string) => Promise<'patient' | 'admin'>; // 관리자 계정이면 'admin' (환자 세션은 시작 안 함)
  signup: (input: SignupInput) => Promise<void>;
  withdraw: (password: string) => Promise<void>;
  setResidency: (answers: ResidencyAnswers) => Promise<Residency>;
  logout: () => void;
}>({
  user: null,
  account: 'guest',
  token: null,
  ready: true,
  loginDemo: () => {},
  login: async () => 'patient',
  signup: async () => {},
  withdraw: async () => {},
  setResidency: async () => 'short_term',
  logout: () => {},
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => readSetting(TOKEN_KEY));
  const [user, setUser] = useState<User | null>(() => (readSessionSetting(DEMO_KEY) === '1' ? DEMO_USER : null));
  const [ready, setReady] = useState(() => !readSetting(TOKEN_KEY));
  const account = accountKeyOf(user);

  // 계정별 저장소(찜·방문 기록 등)가 화면을 그리기 전에 새 계정으로 바뀌게 (useLayoutEffect)
  useLayoutEffect(() => setCurrentAccount(account), [account]);

  const clearToken = useCallback(() => {
    removeSetting(TOKEN_KEY);
    setToken(null);
  }, []);

  // 로그인 만료: 어느 API에서든 401 auth.required가 오면 로그아웃 (지금 토큰일 때만 — 이전 계정의 늦은 응답은 무시)
  const tokenRef = useRef(token);
  tokenRef.current = token;
  useEffect(() => {
    setUnauthorizedHandler((used) => {
      if (used !== tokenRef.current) return;
      // 브라우저 웹 푸시 구독도 풀기 — 같은 기기의 다음 사용자에게 앞 사람 알림이 가고 토글이 "켜짐"으로 보이던 것 (11/30 검증).
      // 토큰이 끝나 서버 구독은 못 지움 → 다음 사람이 켜면 새로 등록됨
      disablePush(null);
      clearToken();
      resetAccountMemory();
      setUser(null);
    });
    return () => setUnauthorizedHandler(null);
  }, [clearToken]);

  // 저장된 토큰이 아직 유효한지 서버에 확인 (로그아웃·만료됐으면 지움)
  useEffect(() => {
    if (!token) return;
    let alive = true;
    api<Me>('/me', { token })
      .then((me) => alive && setUser(toUser(me)))
      .catch((e) => {
        // auth.required는 위의 공통 처리가 로그아웃한다. 그 밖의 401도 토큰을 지움
        if (alive && e instanceof ApiError && e.status === 401) clearToken();
      })
      .finally(() => alive && setReady(true));
    return () => {
      alive = false;
    };
  }, [token, clearToken]);

  // 화면 위 언어를 바꾸면 계정 언어도 저장 (11/26 팀 결정 — 전에는 다음 로그인 때 가입 언어로 돌아감)
  // 로그인 때 계정 언어로 맞추는 것(startSession)은 값이 같아서 보내지 않음. 데모·비로그인은 이 브라우저에만
  useEffect(() => {
    if (!token || !user || user.demo) return;
    const onChange = (lng: string) => {
      if (lng === user.lang || !LANGUAGES.some((l) => l.code === lng)) return;
      api<Me>('/me', { method: 'PATCH', token, body: { preferred_lang: lng } })
        .then((me) => setUser(toUser(me)))
        .catch(() => {}); // 저장 실패해도 화면 언어는 바뀐 그대로
    };
    i18n.on('languageChanged', onChange);
    return () => i18n.off('languageChanged', onChange);
  }, [token, user]);

  const startSession = async (accessToken: string) => {
    const me = await api<Me>('/me', { token: accessToken });
    resetAccountMemory(); // 앞 계정(데모 포함)의 메모리 데이터를 남기지 않음
    writeSessionSetting(DEMO_KEY, null);
    writeSetting(TOKEN_KEY, accessToken);
    setToken(accessToken);
    setUser(toUser(me));
    if (me.preferred_lang && me.preferred_lang !== i18n.language) i18n.changeLanguage(me.preferred_lang);
  };

  const login = async (email: string, password: string): Promise<'patient' | 'admin'> => {
    const r = await api<{ access_token: string }>('/auth/patient/login', {
      method: 'POST',
      body: { email, password },
    });
    // 관리자 계정(11/30): 같은 로그인 칸 → 관리자 토큰. 환자 세션·계정 데이터는 건드리지 않고 /admin으로
    if (tokenRole(r.access_token) === 'admin') {
      saveAdminToken(r.access_token);
      return 'admin';
    }
    await startSession(r.access_token);
    return 'patient';
  };

  const signup = async (input: SignupInput) => {
    const r = await api<{ access_token: string }>('/auth/patient/signup', {
      method: 'POST',
      body: { ...input, residency: withoutBlankNationality(input.residency) },
    });
    await startSession(r.access_token);
  };

  // 체류 형태 다시 답하기 (PUT /me/residency). 판단은 서버가 하고 결과를 돌려줌
  const setResidency = async (answers: ResidencyAnswers) => {
    const me = await api<Me>('/me/residency', { method: 'PUT', token, body: withoutBlankNationality(answers) });
    setUser(toUser(me));
    return me.residency ?? 'short_term';
  };

  const loginDemo = () => {
    resetAccountMemory();
    writeSessionSetting(DEMO_KEY, '1');
    setUser(DEMO_USER);
  };

  const logout = () => {
    // 이 브라우저의 웹 푸시 구독도 풀기 (같은 기기의 다음 사용자에게 앞 사람 알림이 가지 않게, 결정 30)
    disablePush(token).finally(() => token && api('/auth/patient/logout', { method: 'POST', token }).catch(() => {}));
    clearToken();
    writeSessionSetting(DEMO_KEY, null);
    resetAccountMemory(); // 같은 탭에서 다음에 로그인한 사람에게 대화·상담이 보이지 않게
    setUser(null);
  };

  // 탈퇴: 비밀번호 확인 후 서버에서 계정 삭제 표시 + 모든 기기 로그아웃 → 이 브라우저도 로그아웃
  const withdraw = async (password: string) => {
    await api('/me', { method: 'DELETE', token, body: { password } });
    disablePush(null); // 서버 구독은 탈퇴와 함께 지워짐 → 브라우저 구독만 풀기
    clearToken();
    removeAccountData(account); // 이 브라우저에 남은 이 계정의 찜·방문 기록 + 메모리 데이터
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, account, token: user && !user.demo ? token : null, ready, loginDemo, login, signup, withdraw, setResidency, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);

/** 국내 거주 외국인으로 로그인했는지 (결정 28). 유치 금지 대상 → 병원 정보 화면에서 상담·예약·찜 버튼을 숨김 */
export const useIsResident = () => useAuth().user?.residency === 'resident';
