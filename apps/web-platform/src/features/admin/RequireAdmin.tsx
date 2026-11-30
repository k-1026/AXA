import type { ReactNode } from 'react';
import { Navigate } from 'react-router-dom';
import { readAdminToken } from './adminSession';

// /admin은 관리자 토큰이 있을 때만. 없으면 로그인 화면으로 (관리자 버튼 없이 환자 로그인 칸에 관리자 계정 입력)
export function RequireAdmin({ children }: { children: ReactNode }) {
  if (!readAdminToken()) return <Navigate to="/login" replace />;
  return <>{children}</>;
}
