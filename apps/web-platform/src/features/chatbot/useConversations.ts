import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useLocation, useNavigate, useNavigationType } from 'react-router-dom';
import { currentAccount, onAccountReset, type AccountKey } from '../../components/account';
import { ApiError } from '../../components/api';
import { useAuth } from '../../components/auth';
import { readSessionSetting, writeSessionSetting } from '../../components/storage';
import { searchText, uid, useLocalized } from '../../lib/common';
import { askChatbotStream, chatLang, deleteChatSession, getChatSession, listChatSessions, noteBookingSentOnServer } from './chatApi';
import { GREETING, SAMPLE_CONVERSATIONS } from './sampleConversations';
import { replyToChip, replyToText, type BotReply } from './replies';
import { dotDate } from './time';
import type { ChatMessage, ChipAction, ChatText, Conversation } from './types';

// 대화 저장 방식 (마이페이지와 같은 구조). 챗봇은 로그인한 사람만 쓴다 (main.tsx RequireLogin, plan-step7 결정 4)
// - demo: 데모 계정. 예시 대화로 시작, 바꾼 내용은 메모리에만 (탭을 닫으면 사라짐)
// - member: 실제 회원. 질문은 POST /chatbot/ask(AI)로 보내고 서버가 대화를 저장 (7d). 화면 목록은 아직 메모리
//   화면을 열면 서버의 지난 대화 목록을 불러오고(7e), 대화를 고르면 그때 메시지를 불러온다. 카드는 저장하지 않아 글만 보임
// 메모리는 계정별(account 키)로 나누고, 로그아웃·탈퇴하면 모두 지운다 (같은 탭의 다음 사용자에게 보이지 않게)
// 어떤 대화를 보는지는 주소로 정한다 (11/30, Gemini 방식): /chatbot = 새 채팅(목록에 없는 빈 대화),
// /chatbot/{id} = 저장된 대화 (회원은 서버 id, 데모·서버 id가 아직 없는 대화는 화면 id). 첫 질문을 보내면 목록에 넣고 주소를 그 대화로.
// 전에는 목록에 빈 대화를 늘 끼워 두고 보던 대화를 메모리·탭 저장소로 기억해서, 다른 화면에 갔다 오거나 새로고침하면
// 엉뚱한 대화·새 대화가 열렸음
// 다른 화면에 갔다가 메뉴로 /chatbot에 돌아오면 마지막으로 보던 대화로 (계정별, 탭 저장소). 새 채팅은 "새 대화" 버튼으로만
export type ChatMode = 'demo' | 'member';

type ChatNav = { fresh?: boolean } | null; // "새 대화"로 온 /chatbot이면 마지막 대화로 돌리지 않음

// 화면 목록은 이 메모리 하나가 원본이고, 떠 있는 챗봇 화면은 바뀔 때마다 받아 그린다 (11/30 검증).
// 답을 기다리다 다른 화면으로 갔다 돌아와도 새 화면이 그 답을 받게 (전에는 화면마다 state를 따로 들고 있어 "답 준비 중"이 남음)
const memory = new Map<AccountKey, Conversation[]>();
const listeners = new Set<(key: AccountKey) => void>();
const deleted = new Set<string>(); // 첫 답을 기다리는 중에 지운 대화 (답이 오면 그때 생긴 서버 대화도 지움, askServer)
onAccountReset(() => {
  memory.clear();
  deleted.clear();
});

// 서버 에러 코드 → 화면 문구 키 (chat.api.*)
const API_ERRORS: Record<string, string> = {
  network: 'network',
  rate_limited: 'rateLimited', // detail.limit이 sessions면 tooManySessions (askServer)
  'chatbot.unavailable': 'unavailable',
  'auth.required': 'login',
  not_found: 'notFound',
  validation: 'validation',
};

// 서버 대화 id 모양 (uuid). 주소의 id가 이 모양이면 서버에서 불러 볼 수 있음
const isServerId = (s: string) => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(s);

// 주소로 바로 들어온 서버 대화(새로고침·뒤로 가기)는 목록을 받기 전에 "불러오는 중" 대화로 넣는다.
// 서버에서 지워졌으면 불러올 때 404 → 목록에서 빠지고 "찾을 수 없어요"
function withRoute(list: Conversation[], routeId: string | undefined): Conversation[] {
  if (!routeId || !isServerId(routeId) || list.some((c) => c.id === routeId || c.serverId === routeId)) return list;
  return [{ id: routeId, serverId: routeId, createdAt: now(), messages: [], remote: true }, ...list];
}

function load(key: AccountKey, mode: ChatMode, routeId?: string): Conversation[] {
  const base = memory.get(key) ?? (mode === 'demo' ? SAMPLE_CONVERSATIONS : []);
  const list = mode === 'member' ? withRoute(base, routeId) : base;
  memory.set(key, list);
  return list;
}

// 회원 대화는 질문할 때 서버가 저장하므로 여기서는 화면 목록(메모리)만 갱신
function save(key: AccountKey, list: Conversation[]) {
  memory.set(key, list);
  listeners.forEach((l) => l(key));
}

const now = () => new Date().toISOString();

// 챗봇에서 넘어가 예약 화면에서 신청을 보냈을 때: 마지막으로 보던 대화에 완료 안내 한 줄 (12/2).
// AI 답이 아니라 고정 문구 → 'AI 생성' 표시 없음. 서버 대화면 서버에 저장하고(POST …/booking-sent) 서버가 만든 글을 씀
// → 새로고침해도 남음. 서버 대화가 아니거나 저장에 실패하면 화면에만 넣음(fallback). 보던 대화가 없으면 아무것도 하지 않음
export async function noteBookingSent(account: AccountKey, token: string | null, language: string, fallback: string, linkLabel: string) {
  if (account !== currentAccount()) return;
  const last = readSessionSetting(`chat.last@${account}`);
  const conv = memory.get(account)?.find((c) => c.id === last || c.serverId === last);
  if (!last || !conv) return;
  let text = fallback;
  if (token && conv.serverId) {
    try {
      text = (await noteBookingSentOnServer(token, conv.serverId, chatLang(language))).content;
    } catch {
      /* 화면에만 */
    }
  }
  if (account !== currentAccount()) return; // 기다리는 사이 계정이 바뀜
  const msg: ChatMessage = { id: uid(), role: 'bot', text, at: now(), chips: [{ label: linkLabel, action: { kind: 'link', to: '/mypage/bookings' } }] };
  save(account, (memory.get(account) ?? []).map((c) => (c.id === conv.id ? { ...c, messages: [...c.messages, msg] } : c)));
}

function newConversation(): Conversation {
  const at = now();
  return { id: uid(), createdAt: at, messages: [{ id: uid(), role: 'bot', text: GREETING, at }] };
}


/** 마지막 활동 시각: 화면에 있는 마지막 메시지, 아직 안 불러온 서버 대화는 서버의 last_message_at */
export function lastActivity(c: Conversation): string {
  return c.messages[c.messages.length - 1]?.at ?? c.lastMessageAt ?? c.createdAt;
}

/** routeId = 주소의 대화 id (/chatbot/{id}), 없으면 새 채팅.
 *  dock = 옆 패널(ChatDock, 12/1): 주소 대신 패널이 가진 id로 대화를 고름 — 주소를 바꾸지 않음 (보던 화면 그대로) */
export function useConversations(routeId?: string, dock?: { setId: (id: string | undefined) => void }) {
  const { t, i18n } = useTranslation();
  const { user, account, token } = useAuth();
  const mode: ChatMode = user?.demo ? 'demo' : 'member';
  const navigate = useNavigate();
  const fresh = !!(useLocation().state as ChatNav)?.fresh;
  const lastKey = `chat.last@${account}`; // storage.ts가 앞에 "medidaegu."를 붙임

  const [list, setList] = useState<Conversation[]>(() => load(account, mode, routeId));
  // 새 채팅: 목록에 넣지 않은 빈 대화 (인사말만). 첫 질문을 보내면 목록으로 옮기고 새 빈 대화를 만든다
  const [draft, setDraft] = useState<Conversation>(newConversation);
  const [listed, setListed] = useState(false); // 서버 대화 목록을 받았는지
  const accountRef = useRef(account);
  accountRef.current = account;
  const routeRef = useRef(routeId); // 계정이 바뀔 때 지금 주소의 대화를 넣어 두려고
  routeRef.current = routeId;
  const gone = useRef(new Set<string>()); // 서버에 없다고 확인한 대화 id (다시 불러오지 않음)

  // 로그인·로그아웃하면 그 계정의 대화로 바꿔 끼운다
  useEffect(() => {
    setList(load(account, mode, routeRef.current));
    setDraft(newConversation());
    setListed(false);
  }, [account, mode]);

  // 주소로 서버 대화를 열면(목록에 아직 없으면) 불러오는 중 대화로 넣는다
  useEffect(() => {
    if (mode !== 'member' || !routeId || gone.current.has(routeId)) return;
    if (!list.some((c) => c.id === routeId || c.serverId === routeId) && isServerId(routeId)) update((prev) => withRoute(prev, routeId));
  }, [mode, routeId, list]); // eslint-disable-line react-hooks/exhaustive-deps -- update는 바뀌지 않음

  // 메모리가 바뀌면(이 화면이든, 답을 기다리다 닫힌 이전 화면이든) 이 계정 목록을 다시 그린다
  useEffect(() => {
    const on = (key: AccountKey) => {
      if (key === account) setList(memory.get(key) ?? []);
    };
    listeners.add(on);
    return () => {
      listeners.delete(on);
    };
  }, [account]);

  // owner: 요청을 보낸 때의 계정. 응답이 오기 전에 로그아웃·계정 전환이 됐으면 그 결과는 버린다
  // (예전 계정 목록이 새 계정 화면·메모리에 섞이지 않게). 화면이 닫히면 ref가 멈추므로 지금 계정(currentAccount)과 비교
  const update = useCallback((fn: (prev: Conversation[]) => Conversation[], owner: AccountKey = accountRef.current) => {
    if (owner !== currentAccount()) return;
    save(owner, fn(memory.get(owner) ?? []));
  }, []);

  const loading = useRef(new Set<string>()); // 메시지를 불러오는 중인 대화 (같은 요청을 두 번 보내지 않게)
  const [error, setError] = useState<string | null>(null); // 대화 삭제 실패 등 화면 위에 보여 줄 안내

  // 회원: 서버의 지난 대화 목록 (이미 화면에 있는 대화는 그대로)
  useEffect(() => {
    if (mode !== 'member' || !token) return;
    let stop = false;
    const owner = accountRef.current;
    listChatSessions(token)
      .then((rows) => {
        if (stop) return;
        update((prev) => {
          const byId = new Map(rows.map((r) => [r.id, r]));
          // 이미 화면에 있는 대화(새로고침 때 먼저 넣은 대화 포함)도 서버의 날짜·제목으로 맞춘다
          const merged = prev.map((c) => {
            const r = c.serverId ? byId.get(c.serverId) : undefined;
            return r ? { ...c, createdAt: r.created_at, lastMessageAt: r.last_message_at, title: r.title } : c;
          });
          const known = new Set(prev.map((c) => c.serverId).filter(Boolean));
          const fromServer: Conversation[] = rows
            .filter((r) => !known.has(r.id))
            .map((r) => ({ id: r.id, serverId: r.id, createdAt: r.created_at, lastMessageAt: r.last_message_at, title: r.title, messages: [], remote: true }));
          return [...merged, ...fromServer];
        }, owner);
      })
      .catch(() => {}) // 목록을 못 받아도 새 대화는 할 수 있게
      .finally(() => {
        if (!stop) setListed(true);
      });
    return () => {
      stop = true;
    };
  }, [mode, token, update]);

  // 목록은 마지막 메시지가 최근인 순 (서버 목록과 같은 기준)
  // (예시는 +09:00, 새 대화는 UTC 형식이라 문자열이 아닌 시각으로 비교)
  const sorted = useMemo(() => [...list].sort((a, b) => Date.parse(lastActivity(b)) - Date.parse(lastActivity(a))), [list]);

  // 보는 대화 = 주소. 주소에 id가 없으면 새 채팅(draft). 서버 id·화면 id 둘 다로 찾음
  const isDraft = !routeId;
  const found = routeId ? sorted.find((c) => c.id === routeId || c.serverId === routeId) ?? null : null;
  const active = isDraft ? draft : found;
  // 주소의 대화가 없음: 데모는 바로, 회원은 서버에서 없다고 확인했거나 서버 id 모양이 아닐 때 (불러오는 중엔 아님)
  const notFound = !!routeId && !found && (mode === 'demo' || gone.current.has(routeId) || !isServerId(routeId) || listed);

  // 마지막으로 보던 대화 기억 · 메뉴로 /chatbot에 오면 그 대화로 (새 채팅에서 떠났으면 새 채팅 그대로)
  // 뒤로 가기·새로고침(POP)으로 온 /chatbot은 그대로 새 채팅 — 돌려보내면 뒤로 가기가 한 번 먹힘 (11/30 검증)
  const pop = useNavigationType() === 'POP';
  useEffect(() => {
    if (dock) return; // 패널은 자기가 기억함 (ChatDock)
    if (routeId) return void writeSessionSetting(lastKey, notFound ? null : routeId); // 없는 대화는 기억하지 않음
    const last = readSessionSetting(lastKey);
    if (last && !fresh && !pop) navigate(`/chatbot/${last}`, { replace: true });
    else writeSessionSetting(lastKey, null);
  }, [lastKey, routeId, fresh, notFound]); // eslint-disable-line react-hooks/exhaustive-deps -- navigate는 바뀌지 않음, pop은 들어온 때 값

  // 서버 id가 생기면(첫 답) 주소를 그 id로 바꿈 — 방문 기록은 늘리지 않음 (뒤로 가기에 빈 화면이 끼지 않게)
  // 떠 있는 화면에서만: 답을 기다리다 다른 메뉴로 갔으면 주소를 건드리지 않고, 돌아왔을 때 바꾼다 (11/30 검증)
  useEffect(() => {
    if (dock) return;
    if (routeId && found?.id === routeId && found.serverId && found.serverId !== routeId) {
      navigate(`/chatbot/${found.serverId}`, { replace: true });
    }
  }, [routeId, found?.id, found?.serverId]); // eslint-disable-line react-hooks/exhaustive-deps -- navigate는 바뀌지 않음

  // 회원: 서버에서만 받은 대화를 열면 메시지를 불러온다 (첫 인사 + 저장된 글)
  // 불러오는 동안은 입력을 막아(busy) 새 질문이 불러온 글에 덮이지 않게 한다
  useEffect(() => {
    if (!active?.remote || active.loadFailed || !active.serverId || !token || loading.current.has(active.id)) return;
    const { id, serverId, createdAt } = active;
    const owner = accountRef.current;
    loading.current.add(id);
    getChatSession(token, serverId)
      .then((d) =>
        update(
          (prev) =>
            prev.map((c) =>
              c.id !== id
                ? c
                : {
                    ...c,
                    remote: false,
                    messages: [
                      { id: uid(), role: 'bot', text: GREETING, at: createdAt },
                      ...d.messages.map((m): ChatMessage => ({
                        id: uid(),
                        role: m.role === 'user' ? 'user' : 'bot',
                        text: m.content,
                        at: m.created_at,
                        // 응급 안내·거절 문구(refused)는 고정 문구라 "AI 생성" 표시를 하지 않는다
                        ...(m.role === 'assistant' ? { ai: !m.refused } : {}),
                        // 예약 신청 완료 안내: 다시 불러와도 [예약 관리로] 버튼이 남게 (12/2 — 전에는 새로고침하면 글만 남음)
                        ...(m.kind === 'booking_sent' ? { chips: [{ label: t('reserve.toBookings'), action: { kind: 'link' as const, to: '/mypage/bookings' } }] } : {}),
                      })),
                    ],
                  },
            ),
          owner,
        ),
      )
      .catch((e) => {
        // 서버에서 지워진 대화(30일 정리 등)만 목록에서 뺀다 → 그 주소면 "찾을 수 없어요". 그 밖의 오류는 다시 시도할 수 있게
        if (e instanceof ApiError && (e.code === 'not_found' || e.code === 'validation')) {
          gone.current.add(serverId);
          update((prev) => prev.filter((c) => c.id !== id), owner);
        }
        else update((prev) => prev.map((c) => (c.id === id ? { ...c, loadFailed: true } : c)), owner);
      })
      .finally(() => loading.current.delete(id));
  }, [active, token, update]);

  const retryLoad = (id: string) => update((prev) => prev.map((c) => (c.id === id ? { ...c, loadFailed: false } : c)));

  // 새 채팅 = /chatbot (빈 대화는 목록에 넣지 않음). fresh = 마지막 대화로 돌리지 않음
  const startNew = () => (dock ? dock.setId(undefined) : navigate('/chatbot', { state: { fresh: true } satisfies ChatNav }));

  // 목록에서 고르면 그 대화 주소로 (서버 id가 있으면 서버 id — 새로고침해도 열림)
  const select = (id: string) => {
    const c = list.find((x) => x.id === id);
    if (c && dock) dock.setId(c.serverId ?? c.id);
    else if (c) navigate(`/chatbot/${c.serverId ?? c.id}`);
  };

  // 새 채팅에서 첫 질문: 빈 대화를 목록 맨 위에 넣고 주소를 그 대화로 (서버 id는 답이 오면 바꿈)
  const begin = (): Conversation => {
    const c = draft;
    update((prev) => [c, ...prev]);
    setDraft(newConversation());
    if (dock) dock.setId(c.id);
    else navigate(`/chatbot/${c.id}`, { replace: true });
    return c;
  };

  const remove = (id: string) => {
    const target = list.find((c) => c.id === id);
    if (!target) return;
    const owner = accountRef.current;
    if (target.messages.some((m) => m.pending)) deleted.add(id); // 답이 오면 그때 생긴 서버 대화도 지움 (askServer)
    if (mode === 'member' && token && target.serverId) {
      deleteChatSession(token, target.serverId).catch((e) => {
        if (e instanceof ApiError && e.code === 'not_found') return; // 이미 서버에 없음
        // 지우지 못했으면 목록에 되돌리고 알려 준다
        update((prev) => (prev.some((c) => c.id === id) ? prev : [target, ...prev]), owner);
        setError(t('chat.deleteFailed'));
      });
    }
    update((prev) => prev.filter((c) => c.id !== id));
    if (id === active?.id) { // 보던 대화를 지우면 새 채팅으로
      if (dock) dock.setId(undefined);
      else navigate('/chatbot', { replace: true, state: { fresh: true } satisfies ChatNav });
    }
  };

  const push = (id: string, userText: ChatText, reply: BotReply | null) => {
    const at = now();
    update((prev) =>
      prev.map((c) => {
        if (c.id !== id) return c;
        const msgs: ChatMessage[] = [...c.messages, { id: uid(), role: 'user', text: userText, at }];
        if (reply) msgs.push({ id: uid(), role: 'bot', text: reply.text, chips: reply.chips, at });
        return { ...c, messages: msgs, topic: c.topic ?? reply?.topic, dept: reply?.dept ?? c.dept };
      }),
    );
  };

  // 회원: 질문을 바로 보여 주고, 답이 올 때까지 "답을 준비하는 중" 말풍선을 둔다
  const askServer = async (conv: Conversation, userText: string) => {
    if (!token) return;
    const owner = accountRef.current;
    const at = now();
    const waitId = uid();
    update((prev) =>
      prev.map((c) =>
        c.id !== conv.id
          ? c
          : { ...c, messages: [...c.messages, { id: uid(), role: 'user', text: userText, at }, { id: waitId, role: 'bot', text: '', at, pending: true }] },
      ),
    );
    let serverId = conv.serverId;
    let patch: Partial<ChatMessage>;
    const started = performance.now(); // 테스트용 응답 시간 (ChatMessages의 SHOW_TIMING)
    try {
      // 도구 단계마다 "병원 찾는 중…"처럼 말풍선 글을 바꾼다 (12/1). 다른 계정으로 바뀐 뒤 늦게 온 단계는 owner로 막힘
      const onStep = (step: string) =>
        update(
          (prev) => prev.map((c) => (c.id !== conv.id ? c : { ...c, messages: c.messages.map((m) => (m.id === waitId && m.pending ? { ...m, step } : m)) })),
          owner,
        );
      // 답 글 조각: 받은 만큼 말풍선에 이어 붙임 (null이면 지움 — 도구를 부르거나 번역하기 전 글)
      const onText = (piece: string | null) =>
        update(
          (prev) =>
            prev.map((c) =>
              c.id !== conv.id
                ? c
                : { ...c, messages: c.messages.map((m) => (m.id === waitId && m.pending ? { ...m, draft: piece === null ? undefined : (m.draft ?? '') + piece } : m)) },
            ),
          owner,
        );
      const r = await askChatbotStream(token, conv.serverId, userText, chatLang(i18n.language), onStep, onText);
      serverId = r.session_id;
      patch = { text: r.text, cards: r.cards, ai: r.ai_generated, medicalNotice: r.medical_notice, at: now(),
                elapsedMs: performance.now() - started };
    } catch (e) {
      const code = e instanceof ApiError ? e.code : 'unknown';
      if (code === 'not_found') serverId = undefined; // 서버에서 지워진 대화 → 다음 질문은 새 대화로
      // 429는 한도 종류(detail.limit)에 따라 문구가 다르다: sessions = 저장된 대화 수 한도
      const sessionsFull = code === 'rate_limited' && e instanceof ApiError && e.detail.limit === 'sessions';
      patch = { text: t(`chat.api.${sessionsFull ? 'tooManySessions' : API_ERRORS[code] ?? 'error'}`), failed: true,
                elapsedMs: performance.now() - started };
    }
    // 답을 기다리는 동안 사용자가 이 대화를 지웠다면, 그 사이 서버에 새로 생긴 대화도 지운다
    if (deleted.has(conv.id)) {
      deleted.delete(conv.id);
      if (serverId && serverId !== conv.serverId) deleteChatSession(token, serverId).catch(() => setError(t('chat.deleteFailed')));
      return;
    }
    update(
      (prev) =>
        prev.map((c) =>
          c.id !== conv.id ? c : { ...c, serverId, messages: c.messages.map((m) => (m.id === waitId ? { ...m, ...patch, pending: false, step: undefined, draft: undefined } : m)) },
        ),
      owner,
    );
  };

  // 답을 기다리는 중이거나, 지난 대화의 메시지를 아직 불러오지 못했으면 입력을 막는다
  const busy = !!active && (active.messages.some((m) => m.pending) || !!active.remote);
  const shown = useLocalized();

  const send = (text: string) => {
    if (!active || !text.trim() || busy) return;
    const conv = isDraft ? begin() : active;
    if (mode === 'member') return void askServer(conv, text.trim());
    push(conv.id, text.trim(), replyToText(t, text));
  };

  const choose = (label: ChatText, action: ChipAction) => {
    if (!active || busy) return;
    const conv = isDraft ? begin() : active;
    // 빠른 메뉴 "가격 정보"는 회원도 서버(AI)를 거치지 않고 바로 안내 + 가격 가이드 버튼 (2026-11-26).
    // AI는 "어떤 시술?"이라고 되묻고 버튼을 주지 않았다. 이 안내는 이 화면에만 있고 서버 대화 기록에는 저장되지 않는다
    if (mode === 'member' && action.kind === 'topic' && action.topic === 'price') return push(conv.id, label, replyToChip(t, action, conv));
    if (mode === 'member') return void askServer(conv, shown(label)); // 버튼 문구를 질문으로
    push(conv.id, label, replyToChip(t, action, conv));
  };

  const search = (q: string) => {
    const s = q.trim().toLowerCase();
    if (!s) return sorted;
    return sorted.filter(
      (c) =>
        dotDate(c.createdAt).includes(s) ||
        (c.topic && t(`chat.summary.${c.topic}`).toLowerCase().includes(s)) ||
        // 모든 대화에 있는 인사말은 빼고 찾는다
        c.messages.some((m) => m.text !== GREETING && searchText(m.text).toLowerCase().includes(s)),
    );
  };

  return {
    mode,
    busy,
    conversations: sorted,
    active,
    isDraft,
    notFound,
    select,
    startNew,
    remove,
    retryLoad,
    send,
    choose,
    search,
    error,
    dismissError: () => setError(null),
  };
}
