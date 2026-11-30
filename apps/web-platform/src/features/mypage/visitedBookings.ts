import { useConsultThreads } from '../consult/useConsultThreads';
import { displayStatus } from '../consult/types';

// 방문 기록에 자동으로 뜨는 병원: 예약 중 병원이 "방문 완료"로 표시한 건 (최근 방문 먼저)
// 결제 확인(paid)도 방문 완료 뒤라 포함 (11/30 — 전에는 결제 확인되면 방문 기록에서 빠졌음, 예약 화면은 이미 둘 다 완료로 봄)
export function useVisitedBookings() {
  const { bookings } = useConsultThreads();
  return bookings
    .filter((b) => ['visited', 'paid'].includes(displayStatus(b.booking)))
    .sort((a, b) => `${b.booking.date}T${b.booking.time}`.localeCompare(`${a.booking.date}T${a.booking.time}`));
}
