// 챗봇 API (7d, docs/plan-step7-chat-api.md). 로그인한 회원만 — 토큰이 없으면 부르지 않는다
// 카드 형식의 기준은 백엔드 ai/agent/schemas.py (OpenAPI → packages/shared-types가 생기면 그 타입으로 교체)
import { api, apiLines, ApiError } from '../../components/api';

export type ChatLang = 'ko' | 'en' | 'zh-TW' | 'zh-CN' | 'vi' | 'ja';

export interface HospitalBrief {
  hospital_id: number;
  name_ko: string;
  name_en: string;
  district: string;
  departments: string[];
  is_registered_facility: boolean;
  staff_languages: string[];
  interpreter_languages?: string[]; // 통역으로 지원 (병원이 입력한 값, 12/2)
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
        known: { department_code?: string; preferred_slots?: string[]; language?: string; nationality?: string; inquiry?: string;
          visa_needed?: boolean }; // visa_needed: 서버는 안 넣음 — 채팅 안 선택지(BookingChoices)에서 환자가 고른 값 (12/2)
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

// 진행 상태를 받으며 묻기 (12/1, POST /chatbot/ask/stream). step = "thinking" · 도구 이름 · "translate" (i18n chat.progress.*)
// onText: 답 글 조각 (null = 지금까지 받은 조각 지우기 — 도구 호출·번역 전). 최종 글은 돌려주는 ChatResponse.text
// 결과·에러는 askChatbot과 같다. 서버에 stream이 없으면(404·405, 이전 배포) askChatbot으로 다시 묻는다
export async function askChatbotStream(
  token: string,
  sessionId: string | undefined,
  message: string,
  language: ChatLang,
  onStep: (step: string) => void,
  onText?: (piece: string | null) => void,
): Promise<ChatResponse> {
  let result: ChatResponse | null = null;
  let failure: ApiError | null = null;
  try {
    await apiLines('/chatbot/ask/stream', { token, body: { session_id: sessionId ?? null, message, language } }, (line) => {
      const ev = line as StreamEvent;
      if (ev.type === 'status') onStep(ev.step);
      else if (ev.type === 'delta') onText?.(ev.text);
      else if (ev.type === 'reset') onText?.(null);
      else if (ev.type === 'done') result = ev.response;
      else if (ev.type === 'error') failure = new ApiError(ev.status, ev.code, ev.detail ?? {});
    });
  } catch (e) {
    if (e instanceof ApiError && (e.status === 404 || e.status === 405) && e.code !== 'not_found') {
      return askChatbot(token, sessionId, message, language);
    }
    throw e;
  }
  if (failure) throw failure;
  if (!result) throw new ApiError(0, 'network'); // done 없이 끝남 (연결이 중간에 끊김)
  return result;
}

type StreamEvent =
  | { type: 'status'; step: string }
  | { type: 'delta'; text: string }
  | { type: 'reset' }
  | { type: 'done'; response: ChatResponse }
  | { type: 'error'; status: number; code: string; detail?: Record<string, unknown> };

// 챗봇에서 넘어가 예약 화면에서 신청을 보낸 뒤: 그 대화에 "신청 완료 · 확정되면 알림" 고정 문구를 서버에 저장 (12/2).
// 글은 서버가 만들어 돌려줌 → 새로고침해도 대화에 남음. 방금 보낸 요청이 없거나 남의 대화면 404
export const noteBookingSentOnServer = (token: string, sessionId: string, language: ChatLang) =>
  api<{ role: 'assistant'; content: string; refused: boolean; created_at: string }>(
    `/chatbot/sessions/${encodeURIComponent(sessionId)}/booking-sent?language=${encodeURIComponent(language)}`, { method: 'POST', token });

export const deleteChatSession =(token: string, sessionId: string) =>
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
  // kind: 'booking_sent' = 예약 신청 완료 안내 (서버 고정 문구) → [예약 관리로] 버튼을 붙임 (12/2)
  messages: { role: 'user' | 'assistant'; content: string; refused: boolean; created_at: string; kind?: 'booking_sent' | null }[];
}

export const listChatSessions = (token: string) => api<ChatSessionOut[]>('/chatbot/sessions', { token });

export const getChatSession = (token: string, sessionId: string) =>
  api<ChatSessionDetail>(`/chatbot/sessions/${encodeURIComponent(sessionId)}`, { token });
