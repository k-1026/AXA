# backend-contracts.md — 백엔드 A·B 사이의 약속

> **초안** (2026-10-30). 11/4 전에 A·B가 같이 확정 → 그 뒤 변경은 **별도 PR + 상대 승인** + 맨 아래 변경 이력
> 이 파일에 없는 방식으로 상대 모듈을 부르지 않는다. 근거: [backend-plan.md](backend-plan.md), [backend-roles.md](backend-roles.md)

## 1. 파일 주인

| 경로 | 주인 | 상대가 고칠 때 |
|---|---|---|
| `backend/src/core/` | A+B 공동 | PR + 상대 승인 |
| `backend/alembic/` | A | 마이그레이션 생성은 A만 (결정 13) |
| `modules/auth/`, `patient/`, `consent/`, `hospital/`, `price/`, `chatbot/`, `notification/`, `fx/`, `maintenance/` | A | 요청만 |
| `modules/booking/models.py`, `booking/service.py` | B | 요청만 |
| `modules/booking/router_patient.py` | A | — |
| `modules/booking/router_tenant.py` | B | — |
| `modules/tenant/`, `agent/`, `audit/`, `subscription/` | B | 요청만 |
| `scripts/load_hospitals.py`, `export_openapi.py` | A | — |
| `scripts/seed_demo.py` | B | 환자 쪽 가상 데이터는 A가 PR |
| `backend/tests/` | 각자 자기 모듈 + 상대 모듈의 권한·격리 테스트 | — |
| `backend/AGENTS.md`, `docs/backend-contracts.md`, `docs/backend-decisions.md` | A+B 공동 | PR + 상대 승인 |
| `docs/backend-worklog-A.md` / `-B.md` | A / B | 고치지 않음 |

## 2. 예약 요청 상태 코드

| 코드 | 뜻 | 누가 바꾸나 |
|---|---|---|
| `pending` | 대기 (기본값) | 생성 시 |
| `confirmed` | 확정 | 병원 직원(`pending`에서만 — 환자가 고른 시간) / 환자가 `proposed` 수락 (병원이 제안한 시간은 병원이 확정 X, 결정 33) |
| `rejected` | 거절 | 병원 직원 |
| `proposed` | 병원이 다른 시간 제안 | 병원 직원 — 제안 시간은 그 병원 진료시간 안(휴진일·진료 전후·점심이면 422 `validation`, `loc: ["slot"]`; 진료시간 데이터 없으면 막지 않음, 결정 33) |
| `cancelled` | 환자 취소 | 환자 (`pending`·`proposed`에서만) |
| `expired` | 희망 날짜(제안 시간)가 모두 지남 **또는 그 상태가 된 지 48시간 동안 상대가 답하지 않음**(`pending` = 병원, `proposed` = 환자, 이벤트 `reason` = `no_answer`, 결정 46) | 시스템 (`expire_due`, 30분마다) |
| `visited` | 방문 완료 | 병원 직원 (`confirmed`에서) |
| `no_show` | 미방문 | 병원 직원 (`confirmed`에서) |
| `paid` | **결제 확인** (11/27, 결정 38) | 병원 직원 (`visited`에서만) — `POST /tenant/booking-requests/{id}/paid` 본문 `{"amount": 원(부가세 제외, 1 이상), "method": card·cash·transfer·other}` 둘 다 필수(없으면 422 `validation`), 다른 행동에 `amount`·`method` → 422. 응답·목록에 `paid_amount`·`paid_method`. 환자에게 상태 알림. 사후관리는 `visited`·`paid` 둘 다 열림 |

- 미정: 환자가 `proposed`를 거절하면? (`backend-decisions.md`에 결정되면 여기 반영)
- **거절 사유** (`POST /tenant/booking-requests/{id}/reject` 본문 `{"reason": …}`, 선택): `fully_booked`(예약 마감) · `not_offered`(하지 않는 진료) · `needs_consult`(대면 상담 필요) · `other`(기타). `booking_events.reason`에 코드로 저장(마이그레이션 없음), 환자 화면 문장은 프론트 i18n. 목록에 없는 코드 → 422 `validation`, 거절이 아닌 행동에 `reason` → 422

## 3. 토큰 (JWT)

| 칸 | 환자 | 직원 |
|---|---|---|
| `sub` | patient id | staff id |
| `role` | `patient` | `staff` |
| `tenant_id` | 없음 | 병원 tenant id |
| `sid` | 로그인 세션 id (`auth_sessions.id`) | 없음 (직원도 필요하면 B가 같은 방식으로) |
| `exp` | 만료 시각 | 만료 시각 |

- 발급: A(`auth`). 환자 `POST /auth/patient/signup`·`login`, 병원 관계자 `POST /auth/staff/signup`(입점 = 병원 계정 + 대표 직원 `owner`, 등록 유치기관·영업 중만 + 지금은 가상 병원(`is_demo`)만 — 실제 병원 403 `auth.signup_closed`(결정 34), `{email, password, hospital_id, registration_no, consents}`)·`POST /auth/staff/login` — **가입할 때 환자/병원을 나눔**. 직원 토큰은 세션 없음. 검증 의존성(`core/security.py`): `current_patient()`, `current_staff()` — 병원 API는 `current_staff()`로 받은 `tenant_id`로만 조회
- `current_patient()`는 요청마다 DB에서 세션 확인: 로그아웃·만료·탈퇴(계정 삭제)면 401 `auth.required` → **로그아웃하면 그 토큰은 바로 못 씀** (`POST /auth/patient/logout`, 다른 기기 세션은 유지)

## 4. 에러 형식·코드

```json
{"code": "booking.invalid_transition", "message": "…", "detail": {}}
```

| code | HTTP | 언제 |
|---|---|---|
| `auth.required` | 401 | 로그인 필요 |
| `auth.forbidden` | 403 | 역할이 다름 (환자 토큰으로 병원 API 등) |
| `auth.invalid_credentials` | 401 | 이메일 또는 비밀번호가 맞지 않음 (어느 쪽인지 알려주지 않음) |
| `auth.email_taken` | 409 | 이미 가입된 이메일 (환자·직원 각각) |
| `auth.hospital_taken` | 409 | 이미 입점한 병원 (병원 1곳 = 병원 계정 1개, 직원 가입 때) |
| `auth.signup_closed` | 403 | 아직 입점 신청을 받지 않는 병원 (지금은 시연용 가상 병원 `is_demo`만 가입, 결정 34) |
| `auth.too_many_attempts` | 429 | 로그인·탈퇴 비밀번호 실패 초과: 이메일당 15분 5회, IP당 15분 20회 (`detail.retry_after` 초). 성공하면 그 이메일 기록 초기화. 지금은 서버 메모리 → 운영 전 공유 저장소로 |
| `not_found` | 404 | 없거나 **내 것이 아님** (남의 데이터는 403 대신 404) |
| `validation` | 422 | 입력 오류 |
| `consent.required` | 422 | 필수 동의 없음 |
| `residency.required` | 422 | 계정에 체류 형태 답이 없음 → `PUT /me/residency` 먼저 (예약 요청 때, 결정 28) |
| `residency.not_eligible` | 403 | 국내 거주 외국인 → 상담·예약 요청 불가, 정보 열람만 (의료법 제27조 제3항 제2호, 결정 28) |
| `booking.invalid_transition` | 409 | 상태 흐름에 없는 변경 |
| `booking.duplicate` | 409 | (2026-11-26부터 안 씀 — 아래 시간 규칙으로 바뀜) |
| `booking.time_conflict` | 409 | 내 다른 살아 있는 예약(확인 대기·시간 제안·확정, 어느 병원이든) 시간 앞뒤 60분 안. `detail` = `request_id`·`hospital_id`·`slot`·`buffer_minutes` (docs/booking-rules.md) |
| `booking.same_day` | 409 | 같은 병원에 그날 살아 있는 예약(요청)이 이미 있음. `detail` = `request_id`·`date`(한국 날짜) |
| `booking.too_many` | 409 | 처리 전 요청(확인 대기·시간 제안)이 이미 5건. `detail.max` |
| `booking.patient_conflict` | 409 | (병원 쪽) 확정·제안하려는 시간이 그 환자의 다른 **확정** 예약과 60분 이내 → 다른 시간 제안. `detail`은 time_conflict와 같음 |
| `hospital.not_requestable` | 403 | 상담·예약 요청을 받을 수 없는 병원 (`can_request = false`: 유치의료기관 미등록 또는 폐업·영업 미확인). `detail.reason` = `unregistered`/`not_operating`/`not_joined`(등록 기관이지만 메디대구 입점 안 함 = tenant 없음·`requests_enabled=false`, 예약 요청 때만). 병원 정보 공개(목록·상세·챗봇)는 **등록 병원만** — 미등록 병원은 목록에 없고 상세는 404 `not_found` (결정 21) |
| `rate_limited` | 429 | 제출 횟수 초과 · 챗봇 호출 초과(`detail.limit` = `minute`/`day`/`sessions`, `detail.retry_after` 초) |
| `fx.unavailable` | 503 | 환율을 받지 못했고 저장된 값도 없음 |
| `storage.unavailable` | 503 | 사진·영상 저장소(Supabase Storage)를 쓸 수 없음 — 설정 없음·Supabase 오류 (결정 22) |
| `push.unavailable` | 503 | 웹 푸시 VAPID 키가 없음 → 화면은 사이트 안 알림만 (결정 30) |
| `realtime.unavailable` | 503 | 실시간 알림 토큰을 만들 수 없음 (`SUPABASE_URL`·`SUPABASE_JWT_SECRET` 없음) → 화면은 주기 확인 (결정 27) |
| `chatbot.unavailable` | 503 | 모든 LLM 제공자가 실패 (대화는 저장하지 않음, 잠시 뒤 다시) |
| `agent.unavailable` | 503 | 병원 쪽 AI(답장 초안·사후관리 요약)를 만들 수 없음 — LLM 없음·실패·형식이 맞지 않는 답 (12/1, 결정 45) |
| `internal` | 500 | 처리하지 못한 서버 오류 (`detail` = `{}`, 로그에는 예외 종류만) |

- `code`는 프론트 i18n 키로 그대로 씀. 새 코드는 이 표에 먼저 추가

## 5. 서로 호출하는 함수

> 이름·입력·출력만 약속. 내부 구현은 주인 마음. 타입은 `schemas.py`의 Pydantic 모델

| 함수 | 주인 | 호출하는 쪽 | 입력 → 출력 |
|---|---|---|---|
| `booking.service.create_request(db, patient_id, hospital_id, data: BookingCreate, *, commit=True)` | B | A (환자 router) | → `BookingOut`. 동의 확인은 호출 전에 A가. 환자 예약 API는 `commit=False`로 불러 요청서·병원 알림·동의 기록을 **한 번에** commit (11/30) |
| `booking.service.list_for_patient(db, patient_id)` | B | A | → `list[BookingOut]` (승인된 답장만 포함) |
| `booking.service.get_for_patient(db, patient_id, request_id)` | B | A | → `BookingOut` / 없으면 `not_found` |
| `booking.service.patient_accept(db, patient_id, request_id)` | B | A | → `BookingOut` |
| `booking.service.patient_cancel(db, patient_id, request_id)` | B | A | → `BookingOut` |
| `consent.service.require(db, patient_id, kinds: list[str], request_id=None)` | A | A·B | 없으면 `consent.required` |
| `consent.service.record(db, patient_id, kind, version, lang, request_id=None)` | A | A | → `ConsentOut` |
| `notification.service.notify(db, patient_id, kind, request_id, status=None)` | A | B (상태 변경·답장, **commit 전**) | `kind` = status·reply·aftercare. commit하지 않음 → 부르는 쪽 commit에 같이 (결정 27) |
| `notification.service.notify_staff(db, tenant_id, kind, request_id, status=None)` | A | B (요청 생성·환자 상태 변경) · A (질문·사후관리, **commit 전**) | `kind` = request·status·question·aftercare. commit하지 않음 (2026-11-27) |
| `audit.service.log_action(db, tenant_id, actor, action, ref)` | B | A·B | 기록만 |
| `hospital.service.get_basic(db, hospital_id)` | A | B (대시보드 병원 정보) | → `HospitalBasic`(`id`, `ykiho`, `name_ko`, `name_en`, `type_code`, `sggu`, `addr_ko`, `tel`, `is_registered_facility`, `is_demo`, `can_request`) / 없으면 `not_found` |
| `hospital.service.require_requestable(db, hospital_id)` | A | A (요청서 제출 전) | → `HospitalBasic` / 미등록·영업 중 아님이면 403 `hospital.not_requestable` (`detail.reason` = `unregistered`/`not_operating`), 없으면 `not_found` |
| `tenant.service.hospital_info(db, hospital_id)` · `tenant.service.edited_days(db, hospital_id)` | B (A 작성, **B 확인 필요**) | A (챗봇 병원 카드) · B (`booking` 예약 시간 검사·진료시간 집계) | 입점 승인된 병원이 '마이 병원'에서 고친 병원 정보 묶음(`HospitalInfo` dict) / 요일(`mon`…`sun`) → 진료시간 줄(`state`·`open_time`·`close_time`·`lunch_start`·`lunch_end`, `HospitalHours`와 같은 이름). 고친 적 없으면 `None` → 부른 쪽이 공공데이터(`hospital_hours`)를 씀 |

- **요청 가능 병원**: `POST /hospitals/{id}/booking-requests`는 `booking.service.create_request()`를 부르기 **전에** A가 `hospital.service.require_requestable()`을 불러 확인 (false면 403 `hospital.not_requestable`). `can_request` = `is_registered_facility` + `status_verdict = normal` (해외진출법 제24조 제1항 제3호, compliance 2-1). 시연용 가상 병원(`is_demo`)은 시드를 만들 때 포함 여부를 이 줄에 추가
- 챗봇(A)도 `booking.service.list_for_patient`·`get_for_patient`를 부른다 — "내 요청 상태" 답과 제출 확인용, `modules/chatbot/bookings.py` 한 곳에서만. `booking` 모듈이 올라오기 전에는 "요청 없음"으로 동작

## 6. 요청서 입력 (`BookingCreate`, 초안)

| 칸 | 타입 | 필수 | 비고 |
|---|---|---|---|
| `department_code` | str | O | 진료과 코드 = `departments.code` (`dermatology`, `plastic`, `internal`, `ophthalmology` …) |
| `preferred_slots` | list[datetime] | O | 1~3개, 시간대 포함, 지금 이후만 → UTC로 저장 |
| `patient_timezone` | str (IANA, 예 `Asia/Taipei`) | O | 화면 표시용 |
| `lang` | str (`ko`/`en`/`zh-TW`/`zh-CN`/`vi`/`ja`) | O | 요청 언어 (`patients.preferred_lang`·프론트 번역과 같은 6개, `ja`는 2026-11-26 추가) |
| `nationality` | str (국가 코드) | O | |
| `contact_method` | str (`email`/…) | O | |
| `visa_needed` | bool | O | |
| `message` | str | X | 자유 입력 원문 → 번역은 백그라운드 |
| `health_info` | str | X | 있으면 `health` 동의 필수 |
| `consents` | list[{kind, version}] | O | `privacy` 항상 · `health_info`가 있으면 `health` · `message`나 `health_info`가 있으면 번역(해외 LLM)용 `overseas_transfer` (**상담 언어 `lang`이 `ko`면 번역하지 않으므로 묻지 않음**, 11/30) → 빠지면 422 `consent.required` (`detail.missing`). 받은 동의는 그 요청서에 묶어 기록(`consents.booking_request_id`) |
| `residency` | `short_term` | O | 체류 형태(자기 신고). 국내 거주 외국인은 유치 대상이 아니라 요청 불가(의료법 제27조 제3항 제2호) → `short_term` 외에는 422 `validation` (2026-11-18 필수로). **제출 때 한 번 더 확인하는 값** — 판단 기준은 계정의 `residency`(6-6절, 결정 28) |
| `treatment` | str | X | 진료항목 코드 (대시보드 1-2) |

- 요청서의 `privacy` 동의 = **이 요청서 내용을 고른 병원에 전달**하는 데 대한 동의 (가입 때 `privacy`와 별개로 요청서마다). 법적 구조가 제3자 제공(개인정보보호법 제17조 제1항 제1호)인지 처리 위탁(제26조)인지는 **개인정보위 질의 8번 회신 후** 문구 확정 ([plan.md](../subject/plan.md) 11절)

### 6-1. 환자 예약 API (A, `modules/booking/router_patient.py`)

모두 **환자 로그인 필요**. 응답 `PatientBookingOut` = `BookingOut` + `replies[{text_ko, text_translated, sent_at}]`(직원이 보낸 답장만) + `reject_reason`(거절이면 2절 사유 코드, 아니면·사유 없으면 `null`). 요청서 `message`는 저장 뒤 한국어로 번역해 `message_translated`(결정 25, 실패하면 비움)

| 메서드·경로 | 하는 일 | 에러 |
|---|---|---|
| `POST /hospitals/{hospital_id}/booking-requests` | 6절 `BookingCreate` → 201, 상태 `pending`. 먼저 계정 체류 형태 확인(6-6절) | 422 `residency.required`, 403 `residency.not_eligible`, 403 `hospital.not_requestable`(`unregistered`/`not_operating`/`not_joined`), 404 `not_found`, 409 `booking.time_conflict`·`booking.same_day`·`booking.too_many`, 422 `consent.required`·`validation` |
| `GET /me/booking-requests` | 내 예약 요청 목록 (최근 순). 각 항목에 `questions[{text_original, text_translated, created_at}]` (방문 전 내 질문, 결정 32) | — |
| `POST /me/booking-requests/{id}/questions` | `{text(1~1000자)}` → 201 `PatientBookingOut`. 방문 전(`pending`·`proposed`·`confirmed`)에만, 그 요청서에 번역 동의가 있으면 병원용 한국어 번역 (결정 32) | 409 `booking.invalid_transition`, 404, 422, 429 `rate_limited`(요청서당 30개) |
| `GET /me/booking-requests/{id}` | 상세 | 404 `not_found`(남의 것 포함) |
| `POST /me/booking-requests/{id}/accept` | 병원이 제안한 시간 수락 `proposed → confirmed` | 409 `booking.invalid_transition` |
| `POST /me/booking-requests/{id}/cancel` | `{reason?}` (`CANCEL_REASONS`) → `cancelled`, `pending`·`proposed`에서만 | 409, 422 |

### 6-3. 환자 사후관리 API (A, `modules/aftercare/router_patient.py`, aftercare 주인 B — **B 확인 필요**)

모두 **환자 로그인 필요**, 내 요청서만 (남의 것은 404). 규칙은 `aftercare.service`: `patient_open()`(B가 만든 것) + 조회용 `patient_list()`·`patient_messages()`(A가 추가)

| 메서드·경로 | 하는 일 | 에러 |
|---|---|---|
| `GET /me/aftercare` | 내 대화 목록 (최근 메시지 순) `PatientThreadOut{id, request_id, status, last_message_at, last_message, unread}` — `unread` = 내가 마지막으로 보낸 뒤 병원이 보낸 수 | — |
| `GET /me/booking-requests/{id}/aftercare` | 요청서 1건의 대화 + `messages[{id, sender(patient/staff), text_original, text_translated, has_photo, created_at}]` | 404 `not_found`(대화 없음·남의 것) |
| `POST /me/booking-requests/{id}/aftercare/messages` | `{text(1~4,000자), photo?, attachments?[{path, kind(image/video), name}] (4개까지)}` → 201, 첫 메시지면 대화를 엶. 해결된 대화에 보내면 다시 `new` | 409 `booking.invalid_transition`(방문 완료 전·사후관리 미지원 병원), 404, 422 `validation`(빈 글·다른 요청서 경로의 파일) |
| `POST /me/booking-requests/{id}/aftercare/uploads` | `{name, content_type, size, thumb?}` → 201 `{path, kind, upload_url, thumb_upload_url}`. 브라우저가 `upload_url`로 파일을 `PUT`(Content-Type 그대로) 한 뒤 `path`를 `attachments`에 넣어 보냄. 사진이고 `thumb: true`면 썸네일 주소도 → 썸네일(JPEG)을 올리고 첨부에 `thumb: true` (결정 29) | 422(사진·영상 아님, 50MB 초과), 404, 409(위와 같음), 503 `storage.unavailable` |

- 사진·영상(결정 22): Supabase Storage 비공개 버킷 `aftercare-media`, 경로 `{tenant_id}/{request_id}/{무작위}.{확장자}`. 메시지 응답의 `attachments[{kind, name, url}]` — `url`은 1시간짜리 서명된 주소(못 만들면 `null`), 경로는 응답에 넣지 않음. 병원용 `GET /tenant/aftercare/{id}`도 같은 `attachments`
- 지우기(결정 23): 탈퇴(`DELETE /me`)하면 그 환자가 보낸 파일을 바로 삭제하고 메시지 `attachments`를 비움(글·`has_photo`는 남음). 나머지 고아 파일은 7-1 정기 정리가 하루 뒤
- 저장소 설정(`SUPABASE_URL`·`SUPABASE_SERVICE_ROLE_KEY`)이 없으면 업로드는 503 → 화면은 `photo: true`("사진 있음")만 보냄
- 번역(`text_translated`, 결정 25): 환자 글 → 한국어, 직원 글 → 환자 언어. 요청서 번역 동의가 있을 때만, 실패하면 `null`

### 6-2. 병원 상담 답장 API (`modules/booking/router_tenant.py`, booking 주인 B — A가 작성, **B 확인 필요**)

모두 **직원 로그인 필요**, 직원 토큰의 `tenant_id` 요청만 (다른 병원 요청은 404). 답장 저장은 `booking.service.staff_reply()`

| 메서드·경로 | 하는 일 | 에러 |
|---|---|---|
| `POST /tenant/booking-requests/{id}/replies` | `{text, ai_draft?}`(1~2,000자, 한국어. `ai_draft`는 AI 초안에서 시작한 글이면 true, 기본 false — 12/1) → 201 `ReplyOut{id, text_ko, text_translated, sent_at, ai_draft}`. 대시보드 확인 창의 "보내기" = 직원 승인 → 바로 보낸 상태(`sent_at`), `approved_by` = 보낸 직원(직원 행이 없으면 비움). 상태는 바꾸지 않음 | 404 `not_found`, 422 `validation`(빈 글·공백만·2,000자 초과), 401 |
| `POST /tenant/booking-requests/{id}/reply-draft` | **AI 답장 초안** (12/1, 결정 45) → 200 `{text, ai_draft: true}`. **저장하지 않음** → 직원이 고쳐 위 `replies`로 `ai_draft: true`와 함께 보냄. 요청서·환자 글·방문 전 질문·최근 답장 3개를 LLM에 (건강정보 칸 제외, 개인정보 가림). 금액이 든 문장은 코드가 뺌. 열람 기록 `booking.draft` | 404 `not_found`, 422 `consent.required`(`detail.missing = ["overseas_transfer"]` — 번역 동의 없음, 한국어 상담도 같음), 503 `agent.unavailable` |
| `POST /tenant/aftercare/{thread_id}/summary` | **AI 사후관리 요약·키워드** (12/1, 결정 45, aftercare 주인 B) → 200 `ThreadOut`(메시지 포함). 요약 한 줄 → `summary`, 키워드 1~3개 → `tags` 뒤에 더함(직원 태그는 앞에 그대로, 최대 10개). 환자 글은 한국어 번역이 있으면 번역을 보냄. 실패하면 이전 값 그대로. 열람 기록 `aftercare.summary` | 404 `not_found`, 422 `consent.required`(위와 같음)·`validation`(사진만 있음), 503 `agent.unavailable` |
| `GET /tenant/booking-requests`, `GET /tenant/booking-requests/{id}` | 응답이 `TenantBookingOut` = `BookingOut` + `replies[ReplyOut]`(보낸 순)으로 바뀜 (칸 추가만, 기존 칸 그대로). 2026-11-23: `questions[{text_original, text_translated, created_at}]` 추가 (방문 전 환자 질문, 결정 32) | — |

- 번역(`text_translated`, 결정 25): 보낼 때 환자 언어로 (`ai/llm`, 요청서 번역 동의가 있을 때만, 실패하면 비움 → 환자 화면은 원문). AI 초안(`ai_draft`)은 승인 전에는 저장하지 않음 (compliance: 직원 승인 없이 발송 X)
- 환자는 6-1절 `replies`로 봄 (보낸 것만)


### 6-4. 열람 기록 (`modules/audit/`, B — A 작성 · **B 확인 필요**, 결정 24)

| 메서드·경로 | 하는 일 |
|---|---|
| `GET /tenant/audit-logs?limit=` | 자기 병원 기록 최근 순 `[{actor, action, ref, created_at}]` (limit 1~500, 기본 100) |

- 남는 행동: `booking.list`(ref `booking_requests:<건수>`) · `booking.view` · `booking.reply` · `booking.draft`(AI 답장 초안, 12/1)(ref `booking_request:<id>`) · `aftercare.list`·`aftercare.update`(11/30) · `aftercare.view` · `aftercare.reply` · `aftercare.summary`(AI 요약, 12/1)(ref `aftercare_thread:<id>`)
- 내용(글·사진)은 저장하지 않음. 다른 병원 데이터를 열려다 404가 나면 기록 없음
- 열람(`*.list`·`*.view`)은 같은 직원·같은 대상이면 1분에 1줄 (목록은 건수가 달라도 같은 열람), 답장은 매번
- 함수: `audit.service.log_action(db, tenant_id, actor, action, ref)`(5절, commit은 부르는 쪽), 조회 API용 `log_and_commit`

### 6-5. 환자 알림 API (A, `modules/notification/`, 결정 27)

모두 **환자 로그인 필요**, 자기 알림만

| 메서드·경로 | 하는 일 | 에러 |
|---|---|---|
| `GET /me/notifications` | 최근 50개 `[{id, kind(status/reply/aftercare), request_id, hospital_id, status, created_at, read}]` | — |
| `POST /me/notifications/read` | `{ids?}` (비우면 모두) → `{updated}`. 남의 id는 무시 | 422 |
| `GET /me/push/key` | `{public_key}` — VAPID 공개 키 (브라우저 `pushManager.subscribe`용, 결정 30) | 503 `push.unavailable` |
| `POST /me/push/subscriptions` | `{endpoint(https), keys{p256dh, auth}}` → 204. 같은 endpoint면 지금 환자로 옮김 | 422, 503 |
| `DELETE /me/push/subscriptions` | `{endpoint}` → 204 (내 것만) | — |
| `POST /me/notifications/realtime-token` | `{url, token, expires_at}` — Supabase Realtime 접속용 1시간 토큰 (`sub` = 환자 id, `role` = authenticated) | 503 `realtime.unavailable` |

- 기록 시점: `booking._move`(환자가 한 변경 제외) · `booking.staff_reply` · `aftercare.tenant_reply` — 모두 같은 commit
- Supabase: `notifications` RLS 정책 `notifications_own`(authenticated, `patient_id = auth.jwt()->>'sub'`), Realtime 발행 `supabase_realtime`에 추가 (마이그레이션 0010)
- 탈퇴하면 같이 삭제 (FK CASCADE)

**병원(직원) 쪽 실시간 알림** (2026-11-27, 대시보드가 새 요청을 바로 다시 불러오게)

| 메서드·경로 | 하는 일 | 에러 |
|---|---|---|
| `POST /tenant/notifications/realtime-token` | **직원 로그인 필요**. `{url, token, expires_at}` — 1시간 토큰 (`sub` = 직원 id, `tenant_id` = 자기 병원, `role` = authenticated) | 401, 503 `realtime.unavailable` |

- 표 `staff_notifications` (`tenant_id`, `kind` = request·status·question·aftercare, `request_id`, `status`) — 글·건강정보 없음. 마이그레이션 0016
- 기록 시점 (모두 같은 commit, `notification.service.notify_staff()`): `booking.create_request`(request) · `booking._move` 중 **환자가 한 변경**(status: cancelled·confirmed) · `question.ask`(question) · `aftercare.patient_open`(aftercare)
- Supabase: RLS 정책 `staff_notifications_own_tenant`(authenticated, `tenant_id = auth.jwt()->>'tenant_id'`), Realtime 발행에 추가. 병원이 지워지면 같이 삭제 (FK CASCADE)
- 목록 API는 없음 (대시보드는 INSERT를 받으면 기존 목록 API를 다시 부름)

### 6-6. 환자 체류 형태 (A, `modules/patient/`, 결정 28)

`ResidencyIn{country(ISO 2자리 거주국), nationality?(ISO 2자리 국적, 2026-11-27), alien_registration, domestic_residence, health_insurance}` — ① 외국인등록(G-1 제외) ② 국내거소신고 ③ 국민건강보험 가입자·피부양자. **하나라도 true거나 `country = KR`이거나 `nationality = KR`이면 `resident`**, 아니면 `short_term` (compliance 2-1, 결정 36). `nationality`는 판단에만 쓰고 저장하지 않음 (국적은 요청서에서만)

- 예약 요청 본문 `nationality = KR`이면 계정 답과 상관없이 403 `residency.not_eligible` (`detail.reason = korean_nationality`). 챗봇 `prepare_booking_request`도 `not_available`

| 메서드·경로 | 하는 일 | 에러 |
|---|---|---|
| `POST /auth/patient/signup` | 본문에 `residency?: ResidencyIn` 추가 (선택 — 없으면 계정 값 비움) | 422 `validation`(국가 코드 형식) |
| `PUT /me/residency` | `ResidencyIn` → `PatientOut` (다시 답하기: 가입 때 안 했거나 체류 상태가 바뀜) | 401, 422 |
| `GET /me`, `PATCH /me` | `PatientOut`에 `residency`(`short_term`/`resident`/`null`)·`residence_country` 추가 (칸 추가만) | — |

- 챗봇: 계정 값이 있으면 대화 상태보다 우선하고 `record_residency`로 바꿀 수 없음 → `resident`면 조건 맞춤 제안·예약 초안 X (중립 목록 검색은 됨)
- 저장: `patients.residency`·`residence_country`·`residency_answered_at` (마이그레이션 0011). 답만 저장, 근거 서류는 받지 않음 (자기 신고)

## 7. 챗봇 API (A, `modules/chatbot/`, 결정 16)

모두 **환자 로그인 필요**. 경로 앞 `/api/v1`. 응답 모델은 `ai/agent/schemas.py`(카드 형식의 기준) → OpenAPI

| 메서드·경로 | 하는 일 | 에러 |
|---|---|---|
| `POST /chatbot/ask` | `{session_id?, message(1~1000자), language?}` → `{session_id, text, cards[], ai_generated, blocked, medical_notice}`. `session_id`가 없으면 새 대화, `language`가 없으면 계정 선호 언어 | 404 `not_found`(남의·없는 대화), 422 `validation`, 429 `rate_limited`, 503 `chatbot.unavailable` |
| `POST /chatbot/ask/stream` | `/ask`와 같은 입력·결과 + **진행 상태를 한 줄씩** (NDJSON, `application/x-ndjson`): `{"type":"status","step":"thinking"}` → 도구를 부를 때마다 `{"type":"status","step":<도구 이름>}`(번역이면 `"translate"`) → 답 글 조각 `{"type":"delta","text"}`·조각 지우기 `{"type":"reset"}`(도구 호출·번역·재시도 전, `LLM_STREAM_TEXT=false`면 없음) → 마지막 `{"type":"done","response":<ask 응답>}`(이 `text`가 최종 글) 또는 `{"type":"error","status","code","message","detail"}`. status에는 단계 이름만 (도구 인자·대화 글 X) | 401·422(본문 형식)는 HTTP 에러, 그 밖의 에러(404·422 입력값·429·503·500 `internal`)는 HTTP 200 안의 `error` 줄 |
| `GET /chatbot/sessions?limit=` | 내 대화 목록 `[{id, title, lang, created_at, last_message_at}]`, 최근 순, 최대 50 | — |
| `GET /chatbot/sessions/{id}` | 한 대화 + `messages[{role, content, refused, created_at}]` (개인정보를 가린 글만) | 404 `not_found` |
| `DELETE /chatbot/sessions/{id}` | 대화 삭제 → 204 | 404 `not_found` |

- **언어**: `ko`, `en`, `zh-TW`, `zh-CN`, `vi`, `ja`(2026-11-26 추가). 별칭 `zh`·`zh-Hans`→`zh-CN`, `zh-Hant`→`zh-TW`. 그 밖은 422
- **카드** `{type, data}` 9종: `hospital_list`, `hospital_suggestions`, `hospital_detail`, `price_list`, `sources`, `time_slots`, `booking_draft`, `booking_list`, `aftercare_thread`. 숫자·병원 정보는 도구 결과에서 코드가 넣음
- `aftercare_thread` 카드(결정 26): `{status: "opened", thread_id(없으면 ""), booking_id, hospital_id, topic, first_message, notice}` — 메시지는 **보내지 않음**. 화면은 버튼으로 사후관리 화면을 열고 `first_message`를 입력창에 채움, 환자가 보냄
- **요청서 카드**(`booking_draft`)의 `data.request`는 6절 `BookingCreate` 모양(희망 일시 UTC). 프론트 [제출] = `POST /hospitals/{hospital_id}/booking-requests`에 `request` + 환자가 체크한 `consents`(`data.consents_required` 목록)를 그대로. **챗봇 전용 제출 경로 없음**
- **진료과**: 챗봇은 한국어 이름을 받아 `department_code`로 바꿈. 코드 표에 없는 진료과는 병원 찾기까지만, 요청서 불가
- **저장**: 개인정보를 가린 대화 글 + 상태(체류 형태, 초안 일부, 보여 준 병원)만. 도구 결과·카드·초안의 `health_info`·`message`는 저장 X → 지난 대화를 열면 글만 보임. 30일 후 삭제, 탈퇴 즉시 삭제
- **호출 제한**: 계정당 분 10회·일 150회(가정), 계정당 대화 50개. 지금은 서버 메모리 → 운영 전 DB·캐시로

## 7-1. 내부 정리 API (A, `modules/maintenance/`)

| 메서드·경로 | 하는 일 | 에러 |
|---|---|---|
| `GET`·`POST /internal/purge` | 30일 지난 챗봇 대화 + 만료·로그아웃한 로그인 세션 + DB에 없는 하루 지난 사진·영상 파일(결정 23) 삭제 → `{chat_sessions, auth_sessions, media_files}` (지운 수, 저장소 설정 없으면 `media_files` 0) | 404 `not_found`(`CRON_SECRET` 없음 = 꺼짐), 401 `auth.required`(비밀 값 틀림) |

- 인증: `Authorization: Bearer <CRON_SECRET>` (환경변수 `CRON_SECRET`, 16자 이상). Swagger에 숨김
- **예약 작업이 하루 1번 불러야 함** (Vercel Cron 등). 부르지 않으면 30일 보관 정리가 되지 않음. Vercel Cron은 GET + 이 헤더를 자동으로 보냄 (`vercel.json` 설정은 배포 담당이)

## 8. 변경 이력

| 날짜 | 절 | 바뀐 것 | 누가 (A/B) | PR |
|---|---|---|---|---|
| 2026-12-03 | 병원 계정·5 | **병원 정보 수정을 서버에 저장** (결정 47, **리비전 `0024`**: `tenants.hospital_info`(JSON)·`hospital_info_at`, NULL = 고친 적 없음). `PATCH /tenant/me`에 `hospital_info` 추가 — 묶음 전체(`addr`(필수)·`tel`·`email`·`url`·`instagram`·`hours`(월~일 7칸, `["09:00","18:00"]` 또는 null=휴진)·`lunch_week`·`lunch_sat`(`"13:00~14:00"`)·`rcv_week`·`rcv_sat`·`holiday_closed`·`parking`·`parking_fee`·`parking_note`), **null을 보내면 공공데이터 값으로 되돌림**, 칸을 안 보내면 그대로. 형식이 틀리면 422(링크는 http(s)만). `GET /tenant/me` 응답에 `hospital_info`·`hospital_info_at`. 새 `GET /tenant/public-profiles`(로그인 없음): 승인된 입점 병원의 `{hospital_id, ykiho, direct, interpret, info, info_at}` — **`GET /tenant/language-support`는 삭제**(이 API로 합침, `direct`·`interpret`은 입력 전이면 null). 고친 진료시간은 예약 시간 검사(`_check_open`)·첫 답변 시간 집계(`clinic_time.week_hours`)·챗봇 병원 카드(시간·점심·전화·주소)에 반영. 5절에 `tenant.service.hospital_info`·`edited_days` 추가 | 사용자 (B 파일 `tenant/`·`booking/` 수정, **B 확인 필요**) | — |
| 2026-12-03 | 2 | **응답 기한 48시간** (결정 46): `expire_due()`가 대기·제안 요청이 그 상태가 된 지 48시간 지나면 `expired`(이벤트 `reason` `no_answer`). 기준 = 그 상태로 바뀐 마지막 이벤트 시각. 마이그레이션 없음. 환자 알림 문구는 그대로 `status: expired`(문장만 "2일 안에 답이 없었거나 희망 날짜가 지남"으로) | 사용자 (B 파일 수정, B 확인 필요) | - |
| 2026-12-03 | 6-2 | **홍보 링크 삭제** (리비전 0023): 대시보드 '유입·관심' 탭을 없애며 `GET·POST /tenant/promo-links`, `POST /tenant/promo-links/{id}/disable`, `promo_links` 표, `modules/promo` 삭제. `/tenant/analytics/inflow`는 '지난달 한마디'가 써서 남김 | — (사용자 요청) | — |
| 2026-12-02 | 병원 계정 | 응대·통역 언어를 서버에 저장 (**리비전 `0022`**: `tenants.direct_languages`·`interpret_languages`, 쉼표로 이은 코드, NULL = 입력 전). `PATCH /tenant/me`에 `direct_languages`·`interpret_languages`(코드 목록: ko·en·zh-CN·zh-TW·ja·vi·ru·mn·th, 그 밖은 422, 같은 언어가 둘 다면 직접 응대로만) 추가, `GET /tenant/me`가 두 칸을 돌려줌. 새 `GET /tenant/language-support`(로그인 없이): 승인된 병원 중 입력한 곳의 `[{hospital_id, ykiho, direct, interpret}]`. 챗봇 병원 카드에 `interpreter_languages`(기본 `[]`) 추가, `staff_languages`는 병원 입력값이 있으면 그 값(한국어 빼고 중국어는 `zh`) | B | (integration-1201) |
| 2026-12-02 | 7 | 새 `POST /chatbot/sessions/{id}/booking-sent?language=` (환자 토큰): 챗봇에서 넘어가 예약 화면에서 신청을 보낸 뒤, 그 대화에 "예약 신청을 보냈어요 … 확정되면 알림" 고정 문구를 저장하고 `MessageOut`으로 돌려줌. 글은 서버가 만듦(방금 10분 안에 보낸 내 pending 요청 기준, `refused=true` = AI 생성 아님), 같은 글이 있으면 다시 넣지 않음. 남의 대화·방금 보낸 요청 없음 = 404 `not_found`. `MessageOut`(대화 다시 불러오기 포함)에 `kind` 추가: 이 안내면 `"booking_sent"`, 그 밖은 null → 화면이 [예약 관리로] 버튼을 붙임. 기존 엔드포인트 변경 없음. `booking.service.list_for_patient`만 부름(`chatbot/bookings.py` `latest_sent`) | A | (integration-1201) |
| 2026-12-02 | 3·6-2 | **회원 등급 변경 요청**: 새 `POST /tenant/me/plan-request` `{plan}`(직원 토큰, 등급은 안 바뀜 · 지금 등급과 같거나 승인 전 병원이면 422) · `DELETE /tenant/me/plan-request`(요청 취소) · `POST /admin/tenants/{id}/plan-request/approve`·`/reject`(관리자 토큰, 요청 없으면 422). `/tenant/me` 응답에 `plan_request`(대기 중인 희망 등급)·`plan_request_result`(approved·rejected). 관리자 목록 `plan_request` + flags `plan_request`. 새 칸·마이그레이션 없음 — `tenants.requested_plan`을 씀(입점 승인 때 비움) | A | (integration-1201, 커밋 전) |
| 2026-12-02 | 4·6 | 병원 `visited`·`no-show`는 **확정 시간의 한국 날짜부터** (그 전이면 409 `booking.invalid_transition` + `detail.reason: "too_early"`·`detail.date`). 새 에러 코드 없음. 같은 날은 예약 시각 전이어도 됨 | A가 B 파일 수정 (**사용자 지시**, B 확인 필요) | `backend-A-visited-after-slot` → `backend` |
| 2026-12-01 | 7 | 새 `POST /chatbot/ask/stream` (진행 상태 + 답 글 조각 스트리밍, NDJSON). `/ask`는 그대로 | A | `backend-A-chat-stream` → `backend` |
| 2026-12-01 | 4·6-2·6-4 | **병원 쪽 AI** (결정 45): 새 `POST /tenant/booking-requests/{id}/reply-draft`(AI 답장 초안, 저장 안 함) · `POST /tenant/aftercare/{thread_id}/summary`(AI 요약 → `summary`, 키워드 → `tags`) · `replies` 입력에 `ai_draft`(기본 false)·`ReplyOut`에 `ai_draft` 칸 추가 · 새 에러 `agent.unavailable`(503) · 열람 기록 `booking.draft`·`aftercare.summary`. 둘 다 번역 동의가 있을 때만 (없으면 422 `consent.required`) | A가 B 파일 수정 (**사용자 지시**, B 확인 필요) | `backend-A-ai-assist` → `backend` |
| 2026-11-30 | 6-2·3-3 | **대시보드 B·C 묶음** (리비전 0021): `POST /hospitals/page-views`에 `type`(view·click·interest, 기본 view)·`target`(click=버튼 reserve·consult·call·homepage·instagram·email, interest=진료과 목록 코드, view='') — 안 맞으면 422, 같은 방문자·같은 날·같은 대상은 1번 · `POST /hospitals/{id}/booking-requests`의 `treatment`는 그 진료과 목록 안에서만(`hospital/treatments.py`, 밖이면 422) · 새 `GET·POST /tenant/promo-links`·`POST /tenant/promo-links/{id}/disable`(저장만, 코드 8자, 켜진 링크 20개 — 넘으면 409 `promo.limit`) · 새 `GET(from·to)·POST·PATCH·DELETE /tenant/manual-bookings`(병원별 수기 예약) · 새 `POST /me/booking-requests/{id}/satisfaction {score 1~5, tags}`(visited·paid 1번, 두 번째 409 `satisfaction.exists`), `/me/booking-requests` 응답에 `satisfaction_done`만(점수 X) · `inflow`에 `buttons`·`preVisitTopics`·`treatments[].views`(방문 30회 미만이면 null + suppressed `buttons`·`treatments.views`) · `aftercare`에 `satisfaction {avg, n, good, bad}`(3건 미만이면 avg null·칩 [] + suppressed `satisfaction`) (결정 44) | A가 B 영역 포함 (**사용자 지시**, B 확인 필요) | `backend-A-dashboard-bc` → `backend` |
| 2026-11-30 | 6-2 | 대시보드 A 묶음 집계 API 5개 (모두 GET, 직원 토큰, 우리 병원만): `/tenant/analytics/inflow`(언어별 상담·예약 — 5건 미만 `null`·진료항목별 상담) · `booking`(첫 답변 진료시간 기준·취소/거절 사유·반복 변경·희망 요일) · `aftercare`(태그별 수·첫 답변) · `revenue?months=`(방문 월별 결제 확인 금액) · `share?dept=`(플랫폼 비중, 비율만). 기간 `from`·`to` 규칙은 summary와 같음 (최대 366일). 응답 모양은 `docs/대시보드-A-집계-설계-2026-11-30.md` 5절 (결정 43) | A가 B 파일 수정 (**사용자 지시**, B 확인 필요) | `backend-A-dashboard-analytics` → `backend` |
| 2026-11-30 | 3 | 토큰 역할에 `admin` 추가 (sub="admin", tenant_id·sid 없음, 관리자 API는 `current_admin`). 직원 가입 = tenant `status=pending`·`requests_enabled=False` → 관리자 승인 후 사용. `/tenant/me` 응답에 status·reject_reason·plan·premium_end | A | (이 PR) |
| 2026-11-30 | 6-2 | 번역 다시 시도에 상한: 또 실패한 글은 `translation_attempts`(0019)에 셈 → 글마다 3번까지, 같은 글은 10분에 한 번만. 성공하면 기록을 지움, 30일 지난 기록도 지움. 응답 `{translated, failed, left}` 모양은 그대로 (결정 40) | A가 B 모듈 수정 (**사용자 지시**, B 확인 필요) | `backend-A-translate-retry-cap` → `backend` |
| 2026-11-30 | 5 | `create_request`에 `commit=True` 키워드 추가: `False`면 부르는 쪽이 commit. 환자 예약 API가 요청서·병원 알림·동의를 한 번에 저장 (동의 기록이 실패하면 요청서도 안 남음). 기본값은 그대로라 다른 호출은 영향 없음 | A가 B 파일 수정 (**사용자 지시**, B 확인 필요) | `backend-A-booking-consent-atomic` → `backend` |
| 2026-11-30 | 6-1·6-2 | 상담 언어 `ko`면 번역 안 함: 요청서·방문 전 질문·답장·사후관리 글 모두 LLM을 부르지 않고(`translate.needed(lang)`), 다시 번역 대상도 아님. 요청서를 받을 때 `overseas_transfer` 동의도 묻지 않음 (결정 39) | A (**사용자 지시**, B 확인 필요 — `agent/translate.py`는 B 모듈) | `backend-A-ko-no-translate` → `backend` |
| 2026-11-27 | 6-2 | 번역 실패 다시 시도: 번역은 실패하면 그 자리에서 한 번 더, 그래도 빠진 글은 `POST /tenant/translations/retry`(직원, 최대 10개)·`/internal/translations`(1시간마다, 최대 50개)가 다시 번역 (최근 30일·동의 있는 것만). 병원 예약 응답에 `translation_allowed`(번역 동의 여부) 추가 | A가 B 파일 수정 (**사용자 지시**) | `backend-A-translate-retry` → `backend` |
| 2026-11-27 | 6-2 | `GET /tenant/analytics/series`에 `daily=true` (하루 = 한 점, 최대 62일) — 홈 "방문자 수 일별" 카드 | A가 B 파일 수정 (**사용자 지시**) | `backend-A-views-daily` → `backend` |
| 2026-11-27 | 2 | 상태 `paid`(결제 확인) 추가: `visited → paid`, `POST /tenant/booking-requests/{id}/paid {amount, method}`, 응답에 `paid_amount`·`paid_method`, 알림 상태 `paid`, 사후관리는 `paid`도 (결정 38, 마이그레이션 0018) | A가 B 파일 수정 (**사용자 지시**) | `backend-A-paid` → `backend` |
| 2026-11-27 | 5·6-2 | 병원 상세 페이지 조회 기록 `POST /hospitals/page-views` (로그인 없이, `{hospital: ykiho, visitor_key, lang?}` → 204, 없는 병원 404) 신설, 대시보드 `summary`·`series`의 `views`를 채움(`suppressed`에서 뺌). 새 모듈 `modules/pageview`, 마이그레이션 0017 (결정 37) | A (**B 확인 필요** — `booking/analytics.py` 수정) | `backend-A-page-views` → `backend` (`backend-A-staff-realtime`·`backend-A-analytics-series` 다음) |
| 2026-11-27 | 6-2 | 병원 대시보드 그래프용 `GET /tenant/analytics/series?from&to` 신설 (최대 12구간·366일, 구간마다 `now`·`prev`의 요청·확정·방문·취소율 = 그 구간 summary의 now와 같음). 기존 `summary`는 그대로 | A가 B 파일 수정 (**사용자 지시** — B 확인 필요) | `backend-A-analytics-series` → `backend` |
| 2026-11-27 | 6-1·6-6·7 | 체류 형태에 `nationality?` 추가 — 한국 국적이면 `resident` (저장 안 함), 요청서 국적 KR은 403 `residency.not_eligible`(`korean_nationality`), 챗봇 초안도 막음 (결정 36, 칸 추가만, 마이그레이션 없음) | A | `backend-A-residency-nationality` → `backend` |
| 2026-11-27 | 5·6-5 | 병원 실시간 알림: `POST /tenant/notifications/realtime-token`, 표 `staff_notifications`(0016), `notify_staff()`를 `booking.create_request`·`_move`(환자 변경)·`question.ask`·`aftercare.patient_open`에서 호출 (결정 35) | A·B (사용자가 둘 다 담당, booking 파일 수정 — **B 확인 필요**) | `backend-A-staff-realtime` → `backend` |
| 2026-11-26 | 6·7 | 언어 코드에 `ja` 추가 (`patients`·`booking_requests`·`chat_sessions` CHECK, 마이그레이션 0014) · 챗봇 상세 `can_request_consultation` = 입점 병원만 | A·B (사용자가 둘 다 담당) | `backend-chatbot` → `backend` |
| 2026-11-25 | 3·4 | 직원 가입은 가상 병원(`is_demo`)만, 실제 병원은 403 `auth.signup_closed` (설정 `STAFF_SIGNUP_REAL_HOSPITALS`로만 엶, 결정 34) | A (**B 확인 필요**) | `backend-A-contract-signup-closed` → `backend` |
| 2026-11-24 | 2 | 병원 `proposed → confirm` 제거(제안 시간은 환자 수락만), 시간 제안은 진료시간 안만 (결정 33) | A가 B 파일 수정 (**사용자 지시** — B 확인 필요) | `backend-A-vercel-cron` → `backend` |
| 2026-11-23 | 6-3 | 사진 썸네일: 업로드 `thumb?` → `thumb_upload_url`, 첨부 `thumb?`, 응답 첨부에 `thumb_url`(환자·병원, 없으면 null) — 칸 추가만 (결정 29) | A (**B 확인 필요** — aftercare는 B 모듈, `router_tenant` 응답 칸 추가) | `backend-A-media-thumbs` → `backend` |
| 2026-11-23 | 6-1·6-2·7 | 방문 전 환자 질문 `POST /me/booking-requests/{id}/questions`, 환자·병원 예약 응답에 `questions`, 챗봇 `hospital_question` 카드(초안만) (결정 32, 마이그레이션 0013). 챗봇 조건 맞춤 제안·예약 = 입점 가상 병원만 (결정 31) | A (**B 확인 필요** — booking 응답 칸 추가, `router_tenant` 한 곳) | `backend-A-chatbot-demo-flow` → `backend` (`backend-A-web-push` 다음) |
| 2026-11-23 | 4·5·6-5 | 웹 푸시: `/me/push/key`·`/me/push/subscriptions`, 에러 `push.unavailable`, `notify()`가 commit 뒤 푸시 (모양·호출 위치 그대로, 결정 30, 마이그레이션 0012) | A (**B 확인 필요**) | `backend-A-web-push` → `backend` (`backend-A-residency` 다음) |
| 2026-11-23 | 4·6·6-1·6-6 | 환자 체류 형태 6-6 신설(가입 `residency?`, `PUT /me/residency`, `PatientOut` 칸 추가), 예약 요청 전 계정 값 확인, 에러 `residency.required`(422)·`residency.not_eligible`(403) (결정 28, 마이그레이션 0011) | A (**B 확인 필요**) | `backend-A-residency` → `backend` |
| 2026-11-20 | 6-2 | 병원 상담 답장 `POST /tenant/booking-requests/{id}/replies` 신설, 병원 목록·상세 응답에 `replies` 추가 (`TenantBookingOut`) | A (**B 확인 필요** — booking은 B 모듈) | `backend-A-booking-replies` → `backend` |
| 2026-11-17 | 4·5 | **병원 정보 공개는 등록 병원만** (결정 21): `GET /hospitals`(`ids` 포함)·챗봇 병원 찾기는 등록 병원만, 미등록 병원 상세는 404 `not_found`. `get_basic()`·`require_requestable()`(내부 호출)은 그대로 | A (**B 확인 필요**) | `backend-A-contract-registered` → `backend` |
| 2026-11-17 | 2 | 병원 직원 거절에 사유 코드(`fully_booked`/`not_offered`/`needs_consult`/`other`, 선택) | A (**B 확인 필요** — booking은 B 모듈) | `backend-A-contract-reject-reason` → `backend` |
| 2026-11-18 | 4·6 | 환자 예약 API 6-1절 신설, `hospital.not_requestable` 사유 `not_joined` 추가, `residency` 필수(`short_term`만), 동의 조건(`overseas_transfer` = 글 번역 때) 확정, `preferred_slots` 미래만 | A (**B 확인 필요**) | `backend-A-contract-booking-request` → `backend` |
| 2026-11-20 | 6-3 | 환자 사후관리 API 신설 (`/me/aftercare`, `/me/booking-requests/{id}/aftercare[/messages]`), `aftercare.service`에 `patient_list`·`patient_messages` 추가 | A (**B 확인 필요** — aftercare는 B 모듈) | `backend-A-aftercare-patient` → `backend` |
| 2026-11-20 | 4·6-3 | 사후관리 사진·영상 업로드(`…/aftercare/uploads`)·`attachments`, 에러 `storage.unavailable`(503) 추가, 병원용 메시지에도 `attachments` (결정 22, 마이그레이션 0008) | A (**B 확인 필요**) | `backend-A-aftercare-patient` → `backend` |
| 2026-11-20 | 6-3·7-1 | 탈퇴 때 사진·영상 삭제, 정기 정리 응답에 `media_files` (결정 23) | A (**B 확인 필요**) | `backend-A-aftercare-patient` → `backend` |
| 2026-11-20 | 6-1·6-2·6-3·6-4·7 | 열람 기록 API(6-4, 마이그레이션 0009), 메시지 번역(결정 25), 챗봇 `aftercare_thread` 카드에 `booking_id`·보내지 않음(결정 26) | A (**B 확인 필요**) | `backend-A-audit-translate` → `backend` |
| 2026-11-20 | 6-1·6-4 | 환자 예약 응답에 `reject_reason`, 열람 기록은 같은 직원·대상 1분에 1줄 | A (**B 확인 필요**) | `backend-A-audit-translate` → `backend` |
| 2026-11-20 | 4·5·6-5 | 알림 API 6-5 신설, `notify()` 모양 확정(commit 전 호출), 에러 `realtime.unavailable` (결정 27, 마이그레이션 0010) | A (**B 확인 필요**) | `backend-A-notifications` → `backend` |
| 2026-11-18 | 3·4 | 병원 관계자 가입·로그인 경로(`/auth/staff/signup`·`login`), 에러 `auth.hospital_taken`(409) | A (**B 확인 필요**) | `backend-A-contract-staff-auth` → `backend` |
| 2026-11-16 | 4·5 | 에러 `hospital.not_requestable`(403) 추가, `HospitalBasic` 칸 확정(`can_request` 포함), 요청서 제출 전 `require_requestable()`로 확인 | A (**B 확인 필요**) | `backend-A-contract-hospital` → `backend` |
| 2026-11-12 | 1·7-1 | 내부 정리 API `/internal/purge`(`CRON_SECRET`), 새 모듈 `maintenance/`(A) | A (**B 확인 필요**) | `backend-review-fix` → `backend` |
| 2026-11-12 | 4 | 가입 동의 `terms`·`privacy`는 현재 문서 버전(프론트 `features/legal` `updated`, 지금 `2026-11-03`)만 받음 → 아니면 422 `validation` + `detail.invalid[{kind, version, current}]` | A | `backend-review-fix` → `backend` |
| 2026-11-12 | 4 | `auth.too_many_attempts` 구현 (로그인·`DELETE /me` 비밀번호 확인) | A (**B 확인 필요**) | `backend-review-fix` → `backend` |
| 2026-11-12 | 4 | 에러 `internal`(500) 추가 (처리하지 못한 예외도 같은 형식) | A (**B 확인 필요**) | `backend-review-fix` → `backend` |
| 2026-11-11 | 4·5·6·7 | 챗봇 API 7절 신설(`/chatbot/ask`, `/chatbot/sessions` 목록·상세·삭제), 에러 `chatbot.unavailable`(503)·`rate_limited`에 챗봇 호출 추가, 챗봇의 `booking.service` 호출, `BookingCreate.lang` 5개 언어·`department_code` 값, `residency` 칸 제안 | A (**B 확인 필요**) | `backend-A-chatbot` → `backend` |
| 2026-11-04 | 1·4 | 새 모듈 `fx/`(A, 환율), 에러 `fx.unavailable`(503). `DELETE /me` 탈퇴(비밀번호 확인) | A | — |
| 2026-11-05 | — | `DELETE /me` 탈퇴 = 계정 즉시 삭제(결정 15). 응답·코드는 그대로 | A | — |
| 2026-11-04 | 3 | 환자 토큰에 `sid` 추가, `current_patient()`가 DB 세션 확인 (로그아웃 즉시 무효) | A (B 확인 필요) | — |
| 2026-11-04 | 1 | `backend/alembic/` 주인 B → A, `docker-compose.yml` 삭제 (Supabase 사용) | A (B 확인 필요) | — |
| 2026-11-04 | 4 | 입력 오류(FastAPI 기본 422)도 `{code: "validation", …, detail.errors}` 형식으로. `auth.code_invalid` 삭제(인증코드 로그인 안 함), `auth.invalid_credentials`·`auth.email_taken` 추가. 가입 시 14세·필수 동의 없으면 `consent.required` + `detail.age14_confirmed`·`missing` | A (B 확인 필요) | — |
| 2026-10-30 | 전체 | 초안 작성 | — | — |
