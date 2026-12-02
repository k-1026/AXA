import { useEffect, useState } from 'react';
import type { HospitalData } from './types';
import { applyOverride, readOverrides } from './overrides';
import { loadLanguageSupport } from './languageSupport';

type State =
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'ready'; data: HospitalData };

// 메뉴를 옮겨 다녀도 한 번만 받도록 캐시
let cache: Promise<HospitalData> | null = null;

function load(): Promise<HospitalData> {
  cache ??= fetch('/data/hospitals.json').then((res) => {
    if (!res.ok) throw new Error(String(res.status));
    return res.json() as Promise<HospitalData>;
  });
  cache.catch(() => {
    cache = null;
  });
  return cache;
}

// 백엔드(backend/src/modules/hospital)가 생기기 전까지는 정적 JSON을 읽는다
export function useHospitals(): State {
  const [state, setState] = useState<State>({ status: 'loading' });

  useEffect(() => {
    let cancelled = false;
    // 병원이 입력한 응대·통역 언어(서버)도 같이 받아 둠 → 상세 카드·언어 필터가 바로 씀 (실패해도 목록은 그대로)
    Promise.all([load(), loadLanguageSupport()])
      // 병원이 대시보드에서 고친 정보를 덮어씀 (지금은 같은 브라우저 localStorage, overrides.ts)
      .then(([data]) => {
        const ov = readOverrides();
        return !cancelled && setState({ status: 'ready', data: { ...data, items: data.items.map((h) => applyOverride(h, ov)) } });
      })
      .catch(() => !cancelled && setState({ status: 'error' }));
    return () => {
      cancelled = true;
    };
  }, []);

  return state;
}
