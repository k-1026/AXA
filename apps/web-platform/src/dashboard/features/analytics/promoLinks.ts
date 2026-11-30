// 병원 홍보 링크 (11/30 B·C 묶음): GET·POST /tenant/promo-links, POST /tenant/promo-links/{id}/disable
// 이번엔 저장만 — 링크로 들어온 방문·상담 집계(유입 경로)는 추후. 링크 주소 = {사이트}/hospitals/{병원 id}?ch={code}
import { useCallback, useEffect, useState } from 'react';
import { readStaffToken } from '../../../features/staff/staffSession';
import { call, Expired } from './bookingShared';

export type PromoLink = { id: number; name: string; code: string; created_at: string; disabled_at: string | null };

export const PROMO_ERR: Record<string, string> = {
  'promo.limit': '켜진 링크는 20개까지예요. 안 쓰는 링크를 끄고 다시 만들어 주세요',
  validation: '링크 이름을 1~30자로 입력해 주세요',
};

export function promoUrl(hospitalId: string | undefined, code: string) {
  return `${location.origin}/hospitals/${encodeURIComponent(hospitalId ?? 'example')}?ch=${code}`;
}

// 토큰이 없으면(미리보기) 부르지 않음 → 화면이 예시 칩을 씀
export function usePromoLinks(onExpired: () => void) {
  const [list, setList] = useState<PromoLink[] | null>(null);
  const [failed, setFailed] = useState(false);

  const guard = useCallback(async <T,>(fn: () => Promise<T>): Promise<T | undefined> => {
    try {
      return await fn();
    } catch (e) {
      if (e instanceof Expired) onExpired();
      throw e;
    }
  }, [onExpired]);

  const reload = useCallback(async () => {
    try {
      setList(await guard(() => call<PromoLink[]>('/tenant/promo-links')) ?? []);
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }, [guard]);

  useEffect(() => { if (readStaffToken()) reload(); }, [reload]);

  const create = async (name: string) => {
    await guard(() => call<PromoLink>('/tenant/promo-links', { method: 'POST', body: JSON.stringify({ name }) }));
    await reload();
  };
  const disable = async (id: number) => {
    await guard(() => call<PromoLink>(`/tenant/promo-links/${id}/disable`, { method: 'POST' }));
    await reload();
  };
  return { list, failed, create, disable };
}
