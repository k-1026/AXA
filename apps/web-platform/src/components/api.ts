// 백엔드 API 호출. 에러는 백엔드 형식 {code, message, detail}의 code로 구분 (docs/backend-contracts.md 4절)
const BASE = (import.meta.env.VITE_API_URL ?? 'http://localhost:8000').replace(/\/$/, '');
export const API_BASE = `${BASE}/api/v1`; // 병원 대시보드(/dashboard)도 같은 주소를 씀

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string, // 'network'이면 서버에 연결 못 함
    public detail: Record<string, unknown> = {},
  ) {
    super(code);
  }
}

// 로그인 만료(401 auth.required) 때 부를 함수. AuthProvider가 등록해 로그아웃 처리한다 (화면마다 따로 처리하지 않게)
let onUnauthorized: ((token: string) => void) | null = null;
export const setUnauthorizedHandler = (fn: ((token: string) => void) | null) => {
  onUnauthorized = fn;
};

interface Options {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  token?: string | null;
}

export async function api<T>(path: string, { method = 'GET', body, token }: Options = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}/api/v1${path}`, {
      method,
      headers: {
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, 'network');
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const err = new ApiError(res.status, data?.code ?? 'unknown', data?.detail ?? {});
    // 토큰을 보냈는데 로그인이 필요하다고 하면 만료·로그아웃된 토큰 (탈퇴 비밀번호 오류 401 auth.invalid_credentials는 제외)
    if (token && err.status === 401 && err.code === 'auth.required') onUnauthorized?.(token);
    throw err;
  }
  return data as T;
}

// 한 줄씩 오는 응답(NDJSON, 예: POST /chatbot/ask/stream). 줄마다 onLine을 부른다.
// HTTP 에러·연결 실패는 api()와 같은 ApiError (401 auth.required면 로그아웃 처리도 같음)
export async function apiLines(path: string, { method = 'POST', body, token }: Options, onLine: (line: unknown) => void): Promise<void> {
  let res: Response;
  try {
    res = await fetch(`${BASE}/api/v1${path}`, {
      method,
      headers: {
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, 'network');
  }
  if (!res.ok || !res.body) {
    const data = await res.json().catch(() => null);
    const err = new ApiError(res.status, data?.code ?? 'unknown', data?.detail ?? {});
    if (token && err.status === 401 && err.code === 'auth.required') onUnauthorized?.(token);
    throw err;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let rest = '';
  const flush = (text: string) => {
    const parts = text.split('\n');
    rest = parts.pop() ?? '';
    for (const p of parts) if (p.trim()) onLine(JSON.parse(p));
  };
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      flush(rest + decoder.decode(value, { stream: true }));
    }
    flush(rest + decoder.decode() + '\n');
  } catch (e) {
    if (e instanceof ApiError) throw e;
    throw new ApiError(0, 'network'); // 중간에 끊김·깨진 줄
  }
}
