// 챗봇 API (7d, docs/plan-step7-chat-api.md). 로그인한 회원만 — 토큰이 없으면 부르지 않는다
// 카드 형식의 기준은 백엔드 ai/agent/schemas.py (OpenAPI → packages/shared-types가 생기면 그 타입으로 교체)
import { api } from '../../components/api';

export type ChatLang = 'ko' | 'en' | 'zh-TW' | 'zh-CN' | 'vi' | 'ja';

export interface HospitalBrief {
  hospital_id: number;
  name_ko: string;
  name_en: string;
  district: string;
  departments: string[];
  is_registered_facility: boolean;
  staff_languages: string[];
  ai_translation_chat: boolean;
}

export type ChatCard =
  | { type: 'hospital_list'; data: { count: number; hospitals: HospitalBrief[]; note: string } }
  | { type: 'hospital_suggestions'; data: { count: number; suggestions: (HospitalBrief & { match_reasons: string[] })[]; basis: string } }
  | {
      type: 'hospital_detail';
      data: HospitalBrief & { hours: Record<string, string | null>; address_en: string; tel: string; hours_source: string; can_request_consultation: boolean };
    }
  // 가격 가이드(/prices)로 가는 버튼. q = 시술 이름, dept = 진료과 (둘 다 없을 수 있음, 2026-11-26)
  | { type: 'price_guide'; data: { q?: string; dept?: 'dermatology' | 'plastic' | 'internal' | 'ophthalmology' | 'korean_medicine' } }
  | { type: 'price_list'; data: { prices: { hospital_id: number; item: string; item_en: string; min: number; max: number; currency: string }[]; note: string } }
  | {
      // 예약 폼 (12/1, human in the loop): 빈칸이 있을 때. 예약 화면에 known을 채우고 missing은 환자가 직접 (features/chatbot/replay.ts)
      type: 'booking_form';
      data: {
        hospital_id: number;
        hospital_name_en?: string | null;
        known: { department_code?: string; preferred_slots?: string[]; language?: string; nationality?: string; inquiry?: string };
        missing: string[];
      };
    }
  | {
      type: 'booking_draft';
      data: {
        status: 'draft';
        hospital_id: number;
        draft: Record<string, unknown>;
        request: Record<string, unknown>;
        consents_required: string[];
        note: string;
      };
    }
  | {
      // 사후관리 대화 연결 (결정 26): 메시지는 보내지 않음 → 버튼으로 사후관리 화면을 열고 환자가 보냄
      type: 'aftercare_thread';
      data: { status: 'opened'; thread_id: string; booking_id?: string | null; hospital_id: number; topic: string; first_message: string; notice: string };
    }
  | {
      // 방문 전 병원에 보낼 질문 초안 (결정 32): 보내지 않음 → 환자가 카드에서 고치고 [보내기]
      type: 'hospital_question';
      data: { status: 'draft'; booking_id: string; hospital_id: number; hospital_name_en?: string | null; draft: string; notice: string };
    }
  | { type: 'sources' | 'time_slots' | 'booking_list'; data: Record<string, unknown> };

export interface ChatResponse {
  session_id: string;
  text: string;
  cards: ChatCard[];
  ai_generated: boolean;
  blocked: boolean;
  medical_notice: boolean;
}

const LANGS: ChatLang[] = ['ko', 'en', 'zh-TW', 'zh-CN', 'vi', 'ja'];
export const chatLang = (lng: string): ChatLang => (LANGS as string[]).includes(lng) ? (lng as ChatLang) : 'en';

export const askChatbot = (token: string, sessionId: string | undefined, message: string, language: ChatLang) =>
  api<ChatResponse>('/chatbot/ask', { method: 'POST', token, body: { session_id: sessionId ?? null, message, language } });

export const deleteChatSession = (token: string, sessionId: string) =>
  api<void>(`/chatbot/sessions/${encodeURIComponent(sessionId)}`, { method: 'DELETE', token });

// 7e: 지난 대화 (글만 — 카드는 서버에 저장하지 않음)
export interface ChatSessionOut {
  id: string;
  title: string;
  lang: string;
  created_at: string;
  last_message_at: string;
}

export interface ChatSessionDetail extends ChatSessionOut {
  messages: { role: 'user' | 'assistant'; content: string; refused: boolean; created_at: string }[];
}

export const listChatSessions = (token: string) => api<ChatSessionOut[]>('/chatbot/sessions', { token });

export const getChatSession = (token: string, sessionId: string) =>
  api<ChatSessionDetail>(`/chatbot/sessions/${encodeURIComponent(sessionId)}`, { token });
