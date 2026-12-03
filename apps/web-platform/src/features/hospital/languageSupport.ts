// 병원별 진료·상담 언어
// - 공공데이터(심평원·메디컬코리아)에는 응대 언어 항목이 없음 → 병원이 입력하지 않았으면 "정보 없음"이고, 언어 필터에서 지원 병원으로 치지 않음
// - **병원이 대시보드 '마이 병원'에서 입력한 값(서버, GET /tenant/public-profiles)이 있으면 그 값** (12/2 — 전에는 그 브라우저에만 저장)
// - 입력 전의 시연용 가상 병원(DEMO-…)은 아래 예시값 (화면에 '예시' 표시)
import { api } from '../../components/api';
import { editFromInfo, setOverrides, type HospitalEdit, type HospitalInfo } from './overrides';

/** 언어 필터의 언어 (중국어는 간체·번체를 나누지 않음) */
export const SUPPORT_LANGS = ['ko', 'en', 'ja', 'zh', 'vi', 'ru'] as const;
export type SupportLang = (typeof SUPPORT_LANGS)[number];

export interface LanguageSupport {
  /** 의료진·직원과 그 언어로 바로 대화 가능. 병원 입력값은 ko·en·zh-CN·zh-TW·ja·vi·ru·mn·th, 예시값은 SupportLang */
  direct: string[];
  /** 통역사·통역 서비스를 통해 지원 */
  interpret: string[];
  /** 예시 데이터 여부 (화면에 '예시' 표시) */
  sample: boolean;
}

const SAMPLE_SUPPORT: Record<string, Omit<LanguageSupport, 'sample'>> = {
  'DEMO-9001': { direct: ['ko', 'en', 'zh'], interpret: ['ja'] },
  'DEMO-9002': { direct: ['ko', 'en'], interpret: ['zh'] },
  'DEMO-9003': { direct: ['ko', 'zh', 'vi'], interpret: ['en'] },
  'DEMO-9004': { direct: ['ko', 'en', 'vi'], interpret: [] },
};

// 병원이 입력한 값 (병원 id = ykiho). 병원 목록을 받을 때 같이 받아 둠 (useHospitals.ts)
let fromServer = new Map<string, Omit<LanguageSupport, 'sample'>>();
let loading: Promise<void> | null = null;

type PublicProfile = { ykiho: string; direct: string[] | null; interpret: string[] | null; info: HospitalInfo | null };

/** 서버의 병원 입력값(응대·통역 언어 + 병원이 고친 병원 정보, 12/3)을 한 번 받아 둠.
 *  서버가 없거나 실패하면 예시값·공공데이터 그대로 (병원 목록은 계속 보여야 함) */
export function loadPublicProfiles(): Promise<void> {
  loading ??= Promise.race([
    api<PublicProfile[]>('/tenant/public-profiles'),
    new Promise<never>((_, no) => setTimeout(() => no(new Error('timeout')), 4000)),
  ])
    .then((rows) => {
      // 언어를 입력한 병원만 (입력 전이면 예시값·정보 없음)
      fromServer = new Map(rows.filter((r) => r.direct || r.interpret).map((r) => [r.ykiho, { direct: r.direct ?? [], interpret: r.interpret ?? [] }]));
      const edits: Record<string, HospitalEdit> = {};
      for (const r of rows) if (r.info) edits[r.ykiho] = editFromInfo(r.info);
      setOverrides(edits);
    })
    .catch(() => {
      loading = null; // 다음에 다시 시도
    });
  return loading;
}

/** 병원이 대시보드에서 저장한 뒤: 같은 탭의 환자 화면이 다음에 새 값을 받게 */
export function refreshPublicProfiles() {
  loading = null;
}

export function languageSupportOf(hospitalId: string): LanguageSupport | null {
  const mine = fromServer.get(hospitalId);
  if (mine) return { ...mine, sample: false };
  const s = SAMPLE_SUPPORT[hospitalId];
  return s ? { ...s, sample: true } : null;
}

const family = (code: string) => (code.startsWith('zh') ? 'zh' : code);

/** 언어 정보가 없는 병원은 false (지원 가능으로 보지 않음) */
export function supportsAny(hospitalId: string, langs: SupportLang[]): boolean {
  const s = languageSupportOf(hospitalId);
  if (!s) return false;
  const has = new Set([...s.direct, ...s.interpret].map(family));
  return langs.some((l) => has.has(l));
}
