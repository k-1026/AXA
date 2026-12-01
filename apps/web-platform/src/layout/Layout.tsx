import { Outlet, useMatch } from 'react-router-dom';
import { Header } from './Header';
import { Sidebar } from './Sidebar';
import { Footer } from './Footer';
import { NotificationsProvider } from '../features/notifications/NotificationsProvider';
import { useDemoPatientSeed } from '../features/mypage/demoPatientSeed';
import { useEffect } from 'react';
import { recordSiteVisit } from '../features/admin/siteVisit';
import { ChatDock } from '../features/chatbot/ChatDock';

export function Layout() {
  useDemoPatientSeed(); // 시연 환자 계정이면 찜·방문 기록 예시 (한 번만)
  useEffect(() => recordSiteVisit(), []); // 관리자 페이지 '오늘 접속자' (브라우저마다 하루 1번)
  // 챗봇·병원 상담·사후 관리는 화면 높이에 맞춰 입력창을 아래에 붙임 → 푸터는 그 아래(스크롤하면 보임, 넓은 화면만)
  const chatbot = useMatch('/chatbot/*'); // 새 채팅(/chatbot)과 저장된 대화(/chatbot/{id}) 둘 다 (문자열 패턴은 정확히 같은 주소만 잡음)
  const consult = useMatch('/booking');
  const aftercare = useMatch('/aftercare');
  const isChat = chatbot || consult || aftercare;

  return (
    <NotificationsProvider>
      <div className={isChat ? 'app-shell is-chat' : 'app-shell'}>
        <Header />
      <div className="app-body">
        <Sidebar />
        <main className="app-main">
          <Outlet />
        </main>
      </div>
      {!isChat && <Footer />}
      </div>
      {isChat && <Footer chat />}
      {/* 떠 있는 챗봇 (12/1): 오른쪽 아래 버튼 → 옆 패널·아래 시트. 채팅 화면에서는 숨김 */}
      <ChatDock />
    </NotificationsProvider>
  );
}
