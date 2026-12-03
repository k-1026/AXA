import { useEffect } from 'react';

// 모바일 키보드가 열리면 보이는 영역(visualViewport) 높이로 화면을 줄여 입력창이 가려지지 않게 한다
// iOS Safari는 키보드가 열려도 레이아웃 높이가 그대로라 직접 맞춰야 함
export function useVisualViewport() {
  useEffect(() => {
    const vv = window.visualViewport;
    const root = document.documentElement;
    const apply = () => {
      const h = vv ? vv.height : window.innerHeight;
      root.style.setProperty('--chat-vh', `${h}px`);
      // 좁은 화면에서 보이는 높이가 낮으면 대화가 안 보였음 (12/2 사용자 테스트: 휴대폰에서 대화창이 안 보임)
      //  520px 미만(키보드가 열림)이면 사이트 머리말·안내 문구·빠른 버튼을 접어 대화와 입력칸만
      //  (메뉴 줄은 햄버거 메뉴로 바뀌어 평소에도 자리를 차지하지 않음)
      const narrow = window.innerWidth <= 860;
      root.classList.toggle('chat-typing', narrow && h < 520);
      // 키보드가 열릴 때 브라우저가 페이지를 위로 밀어 올린 만큼 되돌린다
      if (vv && vv.offsetTop > 0) window.scrollTo(0, 0);
    };
    apply();
    vv?.addEventListener('resize', apply);
    vv?.addEventListener('scroll', apply);
    window.addEventListener('resize', apply);
    document.body.classList.add('chat-open'); // 뒤 페이지 스크롤 막기
    return () => {
      vv?.removeEventListener('resize', apply);
      vv?.removeEventListener('scroll', apply);
      window.removeEventListener('resize', apply);
      root.style.removeProperty('--chat-vh');
      root.classList.remove('chat-typing');
      document.body.classList.remove('chat-open');
    };
  }, []);
}
