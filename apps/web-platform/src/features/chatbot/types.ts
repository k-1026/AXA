import type { DepartmentKey } from '../hospital/types';
import type { ChatCard } from './chatApi';
import type { KoEn } from '../../lib/common';

// 고정 문구·예시 데이터는 한국어·영어(+있으면 다른 화면 언어)를 함께 갖고, 사용자가 실제로 주고받은 대화는 입력한 언어 그대로 저장
export type ChatText = string | KoEn;

export type Topic = 'hospital' | 'price' | 'interpret' | 'tour';

// 답변 아래 버튼을 눌렀을 때 할 일
export type ChipAction =
  | { kind: 'topic'; topic: Topic }
  | { kind: 'dept'; dept: DepartmentKey }
  | { kind: 'region'; district: string | null }
  | { kind: 'link'; to: string };

export interface Chip {
  label: ChatText;
  action: ChipAction;
}

export interface ChatMessage {
  id: string;
  role: 'bot' | 'user';
  text: ChatText;
  at: string; // ISO 시각
  chips?: Chip[];
  // 아래는 AI 답(회원)일 때만
  cards?: ChatCard[];
  ai?: boolean; // "AI 생성" 표시 (인공지능기본법 제31조). 응급 고정 문구는 false
  medicalNotice?: boolean; // "의료 상담이 아닙니다" 고지
  pending?: boolean; // 답을 기다리는 중
  step?: string; // 기다리는 동안 서버가 알려 준 진행 단계 (chat.progress.*, 12/1)
  draft?: string; // 기다리는 동안 받은 답 글 조각을 이은 것 (최종 글은 text, 12/1)
  failed?: boolean; // 서버 오류로 답을 못 받음
  elapsedMs?: number; // 질문 → 답(또는 오류)까지 걸린 시간. 테스트용 표시 (개발 서버·VITE_SHOW_CHAT_TIMING=true에서만 보임)
}

export interface Conversation {
  id: string;
  createdAt: string; // ISO 시각. 목록 제목은 한국 시간 기준 YYYY.MM.DD
  topic?: Topic; // 목록 보조 정보의 "대화 요약"
  dept?: DepartmentKey; // 병원 찾기 중 고른 진료과
  messages: ChatMessage[];
  sample?: boolean; // 예시 데이터 (실제 상담 기록 아님)
  serverId?: string; // 회원: 서버 대화 id (POST /chatbot/ask의 session_id)
  remote?: boolean; // 회원: 서버 목록에서만 받았고 메시지는 아직 안 불러옴 (열 때 불러옴)
  lastMessageAt?: string; // 회원: 서버 목록의 마지막 메시지 시각 (메시지를 불러오기 전 정렬용)
  title?: string; // 회원: 서버 목록의 대화 제목 (첫 질문, 개인정보 가림). 목록 글자로 씀
  loadFailed?: boolean; // 회원: 메시지 불러오기 실패 (네트워크 등). 다시 시도 버튼을 보여 줌
}
