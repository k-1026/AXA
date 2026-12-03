// 마이페이지 예시 데이터. 로그인·백엔드 연결 전까지 화면 확인용으로만 쓴다
// 병원 방문 일정은 사용자가 직접 등록한 것만 보여준다 (병원 추천 X, docs/compliance.md)

export interface Localized {
  ko: string;
  en: string;
}

type ScheduleKind = 'hospital' | 'experience' | 'tour' | 'plan'; // plan: 내가 직접 넣은 일정 (tripSchedule.ts)

export interface ScheduleItem {
  id: string;
  date: string; // YYYY-MM-DD (한국 시간)
  time: string; // HH:mm
  kind: ScheduleKind;
  title: Localized;
  place: Localized[]; // " · "로 이어 붙여 표시
  addedBy: 'user';
  mapQuery?: string; // 길찾기 링크용 검색어
  /** 내 병원 예약에서 자동으로 온 일정 (12/2): 예약 상태 표시 + 예약 관리로 가는 링크. 지우기는 예약 관리에서(취소) */
  bookingStatus?: 'pending' | 'proposed' | 'confirmed';
}

export interface ChecklistItem {
  key: string; // i18n: mypage.checklist.items.<key>
  done: boolean;
}

// 저장한 병원. 진료과는 마이페이지 필터용
export type SavedDept = 'dermatology' | 'plastic' | 'internal' | 'ophthalmology' | 'korean_medicine' | 'other';

export const SAVED_DEPTS: { key: SavedDept; label: Localized }[] = [
  { key: 'dermatology', label: { ko: '피부과', en: 'Dermatology' } },
  { key: 'plastic', label: { ko: '성형외과', en: 'Plastic Surgery' } },
  { key: 'internal', label: { ko: '내과', en: 'Internal Medicine' } },
  { key: 'ophthalmology', label: { ko: '안과', en: 'Ophthalmology' } },
  { key: 'korean_medicine', label: { ko: '한방', en: 'Korean Medicine' } },
  { key: 'other', label: { ko: '기타', en: 'Other' } },
];

export interface SavedHospital {
  id: string;
  savedAt: string; // YYYY-MM-DD, "최근 저장순" 정렬용
  dept: SavedDept;
  name: Localized;
  area: Localized;
  treatments: Localized[];
  languages: Localized[];
  // 가격은 출처 있는 숫자만 넣는다. 없으면 "가격 확인 중"
  prices: { name: Localized; range?: string }[];
  detailTo: string;
}

export interface MyPageData {
  user: { name: string };
  stats: { saved: number; visits: number };
  trip: { start: string; end: string };
  schedule: ScheduleItem[];
  checklist: ChecklistItem[];
}

export const SAMPLE_MYPAGE: MyPageData = {
  user: { name: 'Emma' },
  stats: { saved: 2, visits: 2 },
  trip: { start: '2026-11-20', end: '2026-11-22' },
  schedule: [
    {
      id: 's1',
      date: '2026-11-20',
      time: '10:00',
      kind: 'hospital',
      title: { ko: '병원 방문', en: 'Hospital visit' },
      place: [{ ko: '중구', en: 'Jung-gu' }],
      addedBy: 'user',
      mapQuery: '대구 중구',
    },
    {
      id: 's2',
      date: '2026-11-20',
      time: '14:00',
      kind: 'experience',
      title: { ko: '약령시 둘러보기', en: 'Yangnyeongsi herbal market' },
      place: [{ ko: '대구 중구', en: 'Jung-gu, Daegu' }],
      addedBy: 'user',
    },
    {
      id: 's3',
      date: '2026-11-21',
      time: '11:00',
      kind: 'tour',
      title: { ko: '대구 시티 투어', en: 'Daegu city tour' },
      place: [
        { ko: '83타워', en: '83 Tower' },
        { ko: '두류공원', en: 'Duryu Park' },
      ],
      addedBy: 'user',
    },
  ],
  checklist: [
    { key: 'visitDateTime', done: true },
    { key: 'route', done: true },
    { key: 'documents', done: false },
    { key: 'language', done: false },
    { key: 'medication', done: false },
    { key: 'cost', done: false },
    { key: 'hospitalNotice', done: false },
  ],
};
