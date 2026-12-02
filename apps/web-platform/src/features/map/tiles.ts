// 지도 타일 주소·출처 (메인 지도·병원 상세가 같이 씀 — 업체를 바꿀 때 여기만 고침)
// OSM 타일 이용 정책 (https://operations.osmfoundation.org/policies/tiles/, 2026-11-27 확인):
// - 주소는 tile.openstreetmap.org 하나만 ({s}. 하위 주소는 느리거나 예고 없이 없어질 수 있음)
// - 출처는 지도 위에 "© OpenStreetMap contributors" 로 잘 보이게
// 시연용 무료 타일이라 보장 없음 → 실제 운영 전에는 타일 업체·자체 서버로 바꿀 것
export const TILE_URL = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
// 고해상도 화면(휴대폰·레티나)은 256px 타일을 2배로 늘려 그려 글자가 깨져 보였음 (12/2 사용자 테스트)
// → detectRetina: 한 단계 더 확대된 타일을 절반 크기로 그림. OSM 타일은 19단계까지라 그 위는 늘려서 그림
export const TILE_OPTIONS = { detectRetina: true, maxNativeZoom: 19, maxZoom: 19 } as const;
export const TILE_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';
