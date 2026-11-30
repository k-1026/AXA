# 대시보드 B·C 묶음 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 수기 예약·홍보 링크를 서버에 저장하고, 버튼·관심 진료항목·방문 전 질문 주제·만족도를 실제로 기록·집계해 대시보드의 남은 예시 카드를 실제 값으로 바꾼다.

**Architecture:** 서버는 리비전 0021 하나(`page_events`에 `target`·type 2개, 새 표 `promo_links`·`manual_bookings`·`satisfaction`)와 직원·환자 API, 기존 `inflow`·`aftercare` 집계 확장. 질문 주제는 집계할 때 키워드 규칙으로 분류. 화면은 환자 쪽(상세 버튼 기록, 폼의 관심 진료항목 칸, 방문 기록의 만족도)과 대시보드(수기 예약·홍보 링크 API, 카드 4곳)를 고친다.

**Tech Stack:** FastAPI + SQLAlchemy 2 + Alembic + pytest(SQLite 메모리) · React 18 + TS + Vite + i18next

**Spec:** `docs/대시보드-BC-설계-2026-11-30.md` (사용자 승인 11/30)

## Global Constraints

- 서버 브랜치 `backend-A-dashboard-bc`(worktree `be-dash`, origin/backend 기준) → PR은 `backend`로. 화면 브랜치 `frontend-dashboard-bc`(worktree `fe-dash`, `frontend-dashboard-preview-card` 위) → PR은 `frontend`로. PR은 사용자가 말할 때만, main은 마지막에 한 번
- 테스트는 저장소 맨 위에서: `PSYCOPG_IMPL=python .venv/Scripts/python.exe -m pytest -q` (be-dash 기준 `C:/Users/Green/Desktop/axa/.venv/Scripts/python.exe`)
- 화면 확인: `npm --prefix apps/web-platform run build` (= `tsc -b && vite build`) + 로컬 크롬
- 병원 API는 `tenant_id`로만, 남의 것은 404 · 다른 병원 숫자 X · 소표본 숨김은 서버 · 값은 코드, 글자는 화면
- `page_events`에 환자 id·IP·기기 정보 X · 만족도는 환자 화면·공개 API에 X, 글 없음
- 새 표는 Postgres에서 RLS 켬(0020과 같은 방식) · 새 모델은 `core/db_models.py`에 import
- 유입 경로(`?ch=` 기록, `channels`)는 하지 않음 — 추후
- 공용 DB에 0021 적용·시연 데이터 다시 넣기는 **사용자 확인 뒤**
- 커밋은 의미 있는 변경 1개 단위, 메시지 끝 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`
- B 파일(`booking/analytics.py`·`booking/router_tenant.py`, 새 `promo`·`manual_booking`·`satisfaction`)은 작업 기록에 "B 확인 필요"

## Review Focus

1. 이미 있는 `view` 기록·집계(홈 방문자·플랫폼 비중·series)가 `type`·`target` 추가 뒤에도 같은 숫자 — `view`만 세는지
2. 만족도: 남의 요청서·방문 전 요청서·두 번째 제출 거절, 점수가 환자 응답(`/me`)·공개 API에 새지 않음
3. 관심 진료항목: 진료과 목록 밖 코드 422, 목록 없는 진료과(내과 등)는 칸이 숨겨지고 `treatment` 안 보냄
4. 질문 주제: 번역 없는 원문(영어·중국어·베트남어·일본어)과 한국어 상담(`ko`) 원문도 분류, 여러 주제 글은 모두 셈
5. 시연 스크립트 `--remove`가 새 표(홍보 링크·만족도·질문·클릭/관심 기록)까지 지우고 실제 병원은 안 건드림

---

### Task 1: 리비전 0021 + 모델

**Files:**
- Modify: `backend/src/modules/pageview/models.py` (EVENT_TYPES·`target`·유일 제약)
- Create: `backend/src/modules/promo/__init__.py`, `promo/models.py` · `backend/src/modules/manual_booking/__init__.py`, `manual_booking/models.py` · `backend/src/modules/satisfaction/__init__.py`, `satisfaction/models.py`
- Modify: `backend/src/core/db_models.py`
- Create: `backend/alembic/versions/20261130_0021_dashboard_bc.py`
- Test: `backend/tests/test_migrations.py`(기존 3개)

**Interfaces — Produces:**
- `pageview.models`: `EVENT_TYPES = ("view", "click", "interest")`, `CLICK_TARGETS = ("reserve", "consult", "call", "homepage", "instagram", "email")`, `PageEvent.target: str` (기본 `""`), 유일 `uq_page_events_once_a_day` = (hospital_id, type, target, visitor_key, day)
- `promo.models.PromoLink`(id BigInt, tenant_id uuid FK CASCADE, name String(30), code String(12) unique, created_at, disabled_at nullable), `PROMO_MAX_ACTIVE = 20`
- `manual_booking.models.ManualBooking`(id uuid, tenant_id FK CASCADE, slot datetime tz, name String(40), treatment String(60) 기본 "", memo String(500) 기본 "", status String(10) CHECK, created_at, updated_at), `MANUAL_STATUSES = ("confirmed", "visited", "no_show", "cancelled")`
- `satisfaction.models.Satisfaction`(id BigInt, request_id uuid FK booking_requests CASCADE unique, score SmallInteger CHECK 1~5, tags JSON list, created_at), `SAT_TAGS = ("kind", "explain", "interpreter", "wait", "price", "facility", "aftercare")`

- [ ] **Step 1:** 모델 4곳 + `db_models.py` import 추가
- [ ] **Step 2:** `pytest backend/tests/test_migrations.py -q` → Expected: `test_빈_DB에_upgrade_head를_하면_모델과_구조가_같다` FAIL (모델에 있고 리비전에 없음)
- [ ] **Step 3:** 0021 작성 (down 0020). `page_events`: `batch_alter_table`로 `target` String(40) NOT NULL server_default `''` 추가, CHECK `ck_page_events_type`을 지우고 `type IN ('view','click','interest')`로 다시, 유일 제약 다시. 새 표 3개 + 인덱스(`ix_promo_links_tenant`, `ix_manual_bookings_tenant_slot`), Postgres면 새 표 RLS 켬. 이름은 0017·0020처럼 `ck_<표>_<이름>` 그대로 넘김(규칙이 앞에 또 붙는 것은 기존과 같음). downgrade는 반대 순서
- [ ] **Step 4:** `pytest backend/tests/test_migrations.py -q` → Expected: 3 passed (head 하나 `0021`)
- [ ] **Step 5:** 커밋 `[add] 리비전 0021: page_events 버튼·관심 기록(target), 홍보 링크·수기 예약·만족도 표`

### Task 2: 버튼·관심 기록 API

**Files:**
- Create: `backend/src/modules/hospital/treatments.py`
- Modify: `backend/src/modules/pageview/service.py`, `pageview/router.py`
- Test: `backend/tests/test_page_views.py`

**Interfaces:**
- Produces: `hospital.treatments.TREATMENTS_BY_DEPT: dict[str, tuple[str, ...]]` = dermatology·plastic `("laser_toning", "botox", "filler", "acne_scar", "melasma")`, ophthalmology `("lasik", "smile_lasik", "cataract", "dry_eye")`; `ALL_TREATMENTS: frozenset[str]`
- Produces: `pageview.service.record_event(db, ykiho: str, visitor_key: str, lang: str | None, type: str = "view", target: str = "", today: date | None = None) -> bool` — `record_view`는 이것을 부르는 얇은 함수로 남김(기존 호출·테스트 그대로)
- `PageViewIn`에 `type: Literal["view","click","interest"] = "view"`, `target: str = Field("", max_length=40)`; 검증: view면 target `""`, click이면 `CLICK_TARGETS`, interest면 `ALL_TREATMENTS` — 아니면 422 `validation`

- [ ] **Step 1: 실패하는 테스트**
  - `test_click_counts_once_per_target_per_day`: 같은 방문자·같은 날 `call` 2번 → 1줄, `homepage` → 새 줄, view 1줄과 따로
  - `test_interest_needs_known_treatment`: API `type=interest,target=botox` 204, `target=unknown` 422, `type=click,target=botox` 422, `type=view,target=call` 422
  - `test_views_count_ignores_clicks_and_interest`: view 1 + click 2 + interest 1 → `count_views`·`views_per_day`·`count_views_by_hospital` 모두 1
- [ ] **Step 2:** `pytest backend/tests/test_page_views.py -q` → FAIL (type·target 없음)
- [ ] **Step 3:** 구현 (중복 확인 조건에 type·target 추가). 집계 함수들이 `type == "view"`로 거르는지 확인(안 거르면 추가)
- [ ] **Step 4:** 같은 명령 → PASS, 이어서 전체 → PASS
- [ ] **Step 5:** 커밋 `[add] 병원 상세 버튼·관심 진료항목 기록 (page-views에 type·target)`

### Task 3: 요청서 진료항목 확인

**Files:** Modify `backend/src/modules/booking/schemas_patient.py` 또는 `router_patient.py` · Test `backend/tests/test_booking_patient.py`

- [ ] **Step 1:** `test_treatment_must_match_department`: dermatology + `botox` 201(`treatment` 저장), dermatology + `lasik` 422, 목록 없는 진료과(`internal`) + 값 있음 422, 값 없음(None) 201
- [ ] **Step 2:** FAIL 확인 → **Step 3:** `TREATMENTS_BY_DEPT.get(department_code, ())` 밖이면 422 `validation` (`loc ["treatment"]`) → **Step 4:** PASS + 전체
- [ ] **Step 5:** 커밋 `[update] 예약 요청 진료항목은 진료과 목록 안에서만`

### Task 4: 홍보 링크 API (저장만)

**Files:** Create `backend/src/modules/promo/service.py`, `promo/router.py` · Modify `backend/src/main.py` · Test `backend/tests/test_promo_links.py`

**Interfaces — Produces:** `GET /tenant/promo-links` → `[{id, name, code, created_at, disabled_at}]`(최근 순) · `POST /tenant/promo-links {name}` → 201 같은 모양 · `POST /tenant/promo-links/{id}/disable` → 200. 코드 = `secrets` 소문자·숫자 8자, 겹치면 다시. 켜진 링크가 `PROMO_MAX_ACTIVE`면 409 `promo.limit`

- [ ] **Step 1:** 테스트 — `test_create_list_disable`, `test_code_is_8_lowercase_alnum_and_unique`, `test_other_tenant_cannot_see_or_disable`(목록에 없음·끄기 404), `test_active_limit_20`(21번째 409, 하나 끄면 다시 됨), `test_requires_staff_token`(401), `test_name_required_and_max_30`(422)
- [ ] **Step 2:** FAIL → **Step 3:** 구현 (헬퍼는 `test_booking_tenant`의 `_tenant`·`_staff_headers`) → **Step 4:** PASS + 전체
- [ ] **Step 5:** 커밋 `[add] 홍보 링크 서버 저장 (만들기·목록·끄기)`

### Task 5: 수기 예약 API

**Files:** Create `backend/src/modules/manual_booking/service.py`, `manual_booking/router.py` · Modify `main.py` · Test `backend/tests/test_manual_bookings.py`

**Interfaces — Produces:** `GET /tenant/manual-bookings?from=YYYY-MM-DD&to=` (한국 날짜, slot 기준, 둘 다 없으면 전부) → `[{id, slot, name, treatment, memo, status}]`(slot 순) · `POST` 201 · `PATCH /{id}`(보낸 칸만) · `DELETE /{id}` 204. 화면 `ManualBooking` 모양과 같은 칸 이름

- [ ] **Step 1:** 테스트 — `test_crud`, `test_range_filter_by_kst_day`, `test_other_tenant_404`(조회·수정·삭제), `test_status_must_be_known`(422), `test_name_and_slot_required`, `test_requires_staff_token`
- [ ] **Step 2:** FAIL → **Step 3:** 구현 → **Step 4:** PASS + 전체
- [ ] **Step 5:** 커밋 `[add] 수기 예약 서버 저장 (병원별)`

### Task 6: 만족도 API

**Files:** Create `backend/src/modules/satisfaction/service.py` · Modify `booking/router_patient.py`(엔드포인트 + `_out`), `booking/schemas_patient.py`(`SatisfactionIn`, `PatientBookingOut.satisfaction_done: bool = False`) · Test `backend/tests/test_satisfaction.py`

**Interfaces — Produces:** `POST /me/booking-requests/{id}/satisfaction {score: 1~5, tags: list[SAT_TAGS] (중복 제거, 최대 7)}` → 201 `PatientBookingOut`(`satisfaction_done: true`). 내 것 아니면 404, 상태가 `visited`·`paid` 아니면 409 `booking.invalid_transition`, 이미 있으면 409 `satisfaction.exists`. `satisfaction.service.submit(db, patient_id, request_id, score, tags)`, `satisfaction.service.done_ids(db, request_ids) -> set[uuid]`

- [ ] **Step 1:** 테스트 — `test_visited_or_paid_once`, `test_not_visited_409`, `test_other_patient_404`, `test_score_and_tags_validated`(0·6·모르는 태그 422), `test_stars_only_ok`(tags 없이 201), `test_me_shows_done_flag_not_score`(`/me/booking-requests` 응답에 `satisfaction_done`만, `score` 키 없음)
- [ ] **Step 2:** FAIL → **Step 3:** 구현 → **Step 4:** PASS + 전체
- [ ] **Step 5:** 커밋 `[add] 방문 완료 뒤 만족도 (별점 필수·선택형 칩, 병원 내부용)`

### Task 7: 방문 전 질문 주제 규칙

**Files:** Create `backend/src/modules/question/topics.py` · Test `backend/tests/test_question_topics.py`

**Interfaces — Produces:** `TOPICS = ("interpreter", "payment", "location", "parking", "cost", "schedule", "preparation", "other")`, `classify(text_original: str, text_translated: str | None) -> set[str]` — 두 글을 소문자로 합쳐 주제별 키워드(한·영·중 간체/번체·베트남어·일본어) 포함 여부, 아무것도 없으면 `{"other"}`

- [ ] **Step 1:** 테스트(파라미터) — 예: "通訳はいますか" → interpreter, "Can I pay with WeChat Pay?" → payment, "Có chỗ đậu xe không?" → parking, "多少钱" → cost, "예약 시간 바꿀 수 있나요" → schedule, "시술 전에 세안하고 가야 하나요" → preparation, "地铁站怎么走" → location, "Is there parking and can I pay by card?" → {parking, payment}, 번역만 걸리는 경우(원문 태국어, 번역 "통역 되나요") → interpreter, "hello" → {other}
- [ ] **Step 2:** FAIL → **Step 3:** 키워드 표 작성 → **Step 4:** PASS
- [ ] **Step 5:** 커밋 `[add] 방문 전 질문 주제 키워드 규칙 (LLM 안 씀)`

### Task 8: 집계 확장 (inflow·aftercare)

**Files:** Modify `backend/src/modules/booking/analytics.py` · Test Create `backend/tests/test_analytics_bc.py`

**Interfaces:**
- Consumes: `PageEvent.type/target`(T2), `BookingQuestion`, `question.topics.classify`(T7), `Satisfaction`(T1·T6)
- Produces (inflow): `treatments[].views: int | None` (관심 `interest` 줄 수, 관심만 있고 상담 없는 항목도 행), `buttons: [{target, n}] | None`, `preVisitTopics: [{topic, n}]`. 기간 안 우리 병원 `view`가 `SHARE_MIN_VIEWS`(30) 미만이면 `buttons=None`·모든 `views=None` + `suppressed`에 `"buttons"`·`"treatments.views"`
- Produces (aftercare): `satisfaction: {avg: float | None (소수 1자리), n, good: [{tag, n}], bad: [{tag, n}]}` — 기간 = 만족도 created_at, 4~5점의 tags → good, 1~3점 → bad, n<`SMALL_AVG`(3)면 avg None + `suppressed`에 `"satisfaction"`

- [ ] **Step 1:** 테스트 — `test_buttons_and_interest_counts`, `test_buttons_hidden_under_30_views`, `test_treatment_row_with_views_only`, `test_pre_visit_topics_counted_per_question_in_period`(남의 병원 질문 제외), `test_satisfaction_avg_good_bad`, `test_satisfaction_hidden_under_3`, `test_other_tenant_events_not_counted`
- [ ] **Step 2:** FAIL → **Step 3:** 구현 → **Step 4:** PASS + 전체(기존 `test_analytics_tabs.py` 그대로 통과)
- [ ] **Step 5:** 커밋 `[update] 대시보드 집계: 버튼·관심 진료항목·방문 전 질문 주제·만족도`

### Task 9: 시연 데이터

**Files:** Modify `backend/scripts/seed_dashboard_demo.py` · Test `backend/tests/test_seed_dashboard_demo.py`

- [ ] **Step 1:** 테스트 — 기존 `test_build_twice_same_counts_and_remove`에 키 `promo_links`·`clicks`·`interests`·`questions`·`satisfaction` > 0 추가, `test_remove_cleans_new_tables`(홍보 링크·만족도·질문·click/interest 0), `test_build_only_demo_hospitals_and_leaves_others`에 실제 병원 홍보 링크·만족도 0
- [ ] **Step 2:** FAIL → **Step 3:** 구현 — 병원당 홍보 링크 3개(인스타그램·블로그·유치업체 A, 코드는 씨앗으로 같은 값), view 방문자 일부가 버튼 클릭·관심(그 병원 진료과 목록), 요청서 일부에 방문 전 질문(언어별 미리 쓴 문장 + 한국어 번역, 주제 골고루), visited·paid의 약 40%에 만족도(점수 분포 4~5 위주, 칩 0~3개). `remove()`가 새 표도 지움(홍보 링크는 가상 병원 tenant의 것만)
- [ ] **Step 4:** PASS + 전체
- [ ] **Step 5:** 커밋 `[update] 대시보드 시연 데이터: 홍보 링크·버튼·관심·방문 전 질문·만족도`

### Task 10: 환자 화면 — 버튼·관심 기록, 관심 진료항목 칸

**Files:**
- Modify: `apps/web-platform/src/features/hospital/pageView.ts` (`recordEvent`)
- Create: `apps/web-platform/src/features/hospital/treatments.ts` (`TREATMENTS_BY_DEPT` — 서버와 같은 코드, `treatmentsFor(depts: string[]): string[]`)
- Modify: `pages/HospitalDetailPage.tsx`(버튼 6개 onClick), `pages/ReservePage.tsx`, `features/consult/BookingForm.tsx`, `features/consult/bookingApi.ts`(`BookingExtra.treatment?: string` → body `treatment`), `i18n/locales/*.json` 6개(`treatment.<code>`, `booking.treatment`·`booking.treatmentNone`)

**Interfaces — Produces:** `recordEvent(hospital: string, type: 'click' | 'interest', target: string, lang: string): void` (직원 탭·같은 날 같은 target은 안 보냄 — `recordPageView`와 같은 규칙)

- [ ] **Step 0:** `fe-dash`에서 `git checkout -b frontend-dashboard-bc frontend-dashboard-preview-card` (미리보기 카드 고친 것 위)
- [ ] **Step 1:** 구현 — 칸은 진료과 선택 바로 아래 "관심 진료항목 (선택)", 맨 앞 "선택 안 함", 목록 없으면 칸 숨김, 바꾸면 `interest` 기록, 신청할 때 `extra.treatment`
- [ ] **Step 2:** `npm --prefix apps/web-platform run build` → Expected: 통과
- [ ] **Step 3:** 로컬 크롬: 상세 페이지에서 전화·홈페이지 누르면 `POST /hospitals/page-views` 204(type click), 예약 화면 칸에서 고르면 interest 204, 신청 몸에 `treatment` (환자 로그인은 사용자가 직접)
- [ ] **Step 4:** 커밋 `[add] 병원 상세 버튼·관심 진료항목 기록 + 예약·상담 폼에 '관심 진료항목 (선택)' 칸`

### Task 11: 환자 화면 — 만족도

**Files:** Create `apps/web-platform/src/features/mypage/SatisfactionForm.tsx` · Modify `pages/VisitsPage.tsx`, `features/consult/bookingApi.ts`(`rateVisit(token, id, score, tags)`, `ServerBooking.satisfaction_done`), `features/consult/types.ts`(`satisfactionDone?: boolean`), `toLocal`, 스타일 파일, `i18n/locales/*.json`(`mypage.visits.rate*`, `satTag.<code>`)

- [ ] **Step 1:** 구현 — 방문 완료 + `serverId` 있는 건에만 "만족도 남기기" → 별 5개(필수) → 칩(4~5점 "좋았던 점", 1~3점 "아쉬운 점", 여러 개, 건너뛰기 가능) → 제출. 안내 "병원에만 전달되고 공개되지 않아요". 낸 건 "보냈어요". 409면 "보냈어요"로
- [ ] **Step 2:** 빌드 통과 → **Step 3:** 로컬 크롬(사용자 로그인)에서 제출 201, 다시 열면 "보냈어요"
- [ ] **Step 4:** 커밋 `[add] 마이페이지 방문 기록에 만족도 (별점 + 선택형, 비공개)`

### Task 12: 대시보드 — 수기 예약·홍보 링크·카드 4곳

**Files:**
- Modify: `dashboard/features/analytics/manualBookings.ts`(list·save·remove → API, 토큰 없으면 지금처럼 localStorage), `analyticsApi.ts`(타입: `InflowRes.buttons`·`preVisitTopics`, `AftercareRes.satisfaction`), `bookingShared.tsx`(라벨 `BUTTON`·`TOPIC`(+개선 제안 글)·`SAT_TAG`), `tabs/InflowTab.tsx`(홍보 링크 카드 API, 버튼 카드, 진료항목 관심 칸, 방문 전 질문 카드), `AftercareStatusTiles.tsx`(만족도 타일)
- Create: `dashboard/features/analytics/promoLinks.ts` (`listPromo`·`createPromo`·`disablePromo`)

- [ ] **Step 1:** 구현 — 홍보 링크 주소 `${location.origin}/hospitals/${profile.hospital.id}?ch=${code}` + 복사 버튼, 끄기, 추천 이름 칩. "경로별 방문 → 상담 → 예약"은 예시 그대로. 미리보기 모드는 `sample.ts`. 실패 문구·"집계 전"은 A와 같은 방식
- [ ] **Step 2:** 빌드 통과 → **Step 3:** 로컬 크롬(9001 직원, 0021이 적용된 DB): 카드 값 = SQL로 센 값, 수기 예약을 다른 탭(같은 직원)에서도 보임, 홍보 링크 만들기·끄기
- [ ] **Step 4:** 커밋 `[update] 대시보드: 수기 예약·홍보 링크 서버 저장, 버튼·관심 진료항목·방문 전 질문·만족도 카드 실제 값`

### Task 13: 문서·공용 DB·마무리

**Files:** `docs/backend-contracts.md`(변경 이력), `docs/backend-decisions.md`(결정 44), `docs/dashboard-integration.md`(3절 상태), `docs/backend-worklog-A.md`

- [ ] **Step 1:** 문서 반영 (B 확인 필요 표시)
- [ ] **Step 2:** **사용자에게 확인** 받은 뒤: 공용 DB 0020 → 0021, 시연 데이터 다시 넣기(`seed_dashboard_demo.py`), Supabase 보안 경고 확인
- [ ] **Step 3:** 전체 테스트 PASS, 화면 빌드 통과, `git merge-tree`로 backend·frontend·main과 충돌 없음
- [ ] **Step 4:** 커밋·push (PR은 사용자 요청 때)
