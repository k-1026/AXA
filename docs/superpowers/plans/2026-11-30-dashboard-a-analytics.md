# 대시보드 A 묶음 (집계 API + 시연 데이터 + 카드 연결) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 병원 대시보드의 예시값 카드 9곳을 이미 DB에 있는 데이터로 센 실제 값으로 바꾸고, 가상 병원에 12개월 시연 데이터를 넣는다.

**Architecture:** 서버는 기존 `booking/analytics.py`(summary·series가 있는 곳)에 집계 함수를 더하고 `booking/router_tenant.py`에 `GET /tenant/analytics/{inflow,booking,aftercare,revenue,share}`를 붙인다. 진료시간 기준 분 계산은 새 파일 하나로 분리. 화면은 `staffGet`을 쓰는 작은 훅으로 카드마다 API 값을 받아 `sample.ts` 자리를 바꾼다. 시연 데이터는 `seed_flow_demo.py`와 같은 방식의 새 스크립트.

**Tech Stack:** FastAPI · SQLAlchemy 2 (동기) · pytest(메모리 SQLite) · React 18 + TypeScript + Vite

**Spec:** `docs/대시보드-A-집계-설계-2026-11-30.md` (11/30 사용자 승인). 기존 초안 `docs/dashboard-integration.md` 3-1·5-1·5-2

## Global Constraints
- 서버 브랜치 `backend-A-dashboard-analytics`는 `origin/backend`에서, 화면 브랜치 `frontend-dashboard-analytics`는 **`origin/main`에서**. push까지만, PR은 사용자가 말할 때 (`backend`·`frontend`로). main 직행 X
- 기간 `from`·`to` = 한국 날짜, 기본 이번 달 1일~오늘, `from > to`이거나 366일 넘으면 422 `validation` (`summary`와 같은 규칙). 지난 기간 = 바로 앞 같은 길이
- 응답 값은 코드(`lang`·`reason`·`day`=`mon`…`sun`·`treatment`), 화면 글자는 프론트
- 소표본: 언어 칸 상담 **5건 미만** → `consults`·`bookings` 둘 다 `null` + `suppressed`에 `"languages.<lang>"` / 첫 답변·사후관리 평균 응답 **3건 미만** → `null` / 전체 방문 **30회 미만** → `share.views`·`deptViews` `null` / 전체 요청 **5건 미만** → `share.requests` `null`
- 다른 병원 숫자·순위는 어떤 응답에도 X (`share`는 비율만)
- 진료시간을 모르면 평일 09:00~18:00 · 점심 12:30~13:30, 토·일 휴무 (화면 `waitTime.tsx` `FALLBACK`과 같음)
- 시연 데이터는 가상 병원 9001~9004(`hospitals.is_demo`)에만, 환자 `dash-demo-<n>@example.com`, 국적 KR·언어 ko 없음, LLM 안 부름, 알림 안 만듦, 처리 전(대기·시간 제안) 요청은 병원당 2건 이하
- B 파일(`booking/analytics.py`·`router_tenant.py`) 수정은 사용자 지시 → 작업 기록에 "B 확인 필요"
- 커밋 메시지 `[add]`·`[update]`·`[fix]` + 한국어 한 줄 + `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`

## Review Focus
1. **한국 날짜 경계**: 한국 시간 11/30 23:30(UTC 11/30 14:30)에 온 요청은 11월, 12/1 00:10(UTC 11/30 15:10)은 12월로 셈 → Task 2 테스트 `test_inflow_kst_month_boundary`
2. **진료시간 데이터가 없는 병원**: `hospital_hours` 행이 없어도 500 없이 가정값으로 셈 → Task 1 테스트 `test_week_hours_fallback_when_no_rows`
3. **희망 일시가 비었거나 형식이 깨진 요청**: 요일 집계에서 빼고 500 없음 → Task 2 테스트 `test_preferred_days_skips_bad_slots`
4. **`share`의 진료과가 우리 병원에 없거나 전체가 0**: 나누기 0 없이 `null` → Task 3 테스트 `test_share_unknown_dept_and_empty_platform`
5. **화면이 새 API가 없는 서버(404)를 만남**: 카드가 깨지지 않고 "불러오지 못했어요" → Task 7 Step "404 확인"

---

### Task 1: 진료시간 기준 분 계산 (서버)

**Files:**
- Create: `backend/src/modules/booking/clinic_time.py`
- Test: `backend/tests/test_clinic_time.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class DayHours: open: time; close: time; lunch: tuple[time, time] | None`
  - `Week = dict[int, DayHours | None]` (0=월 … 6=일)
  - `FALLBACK_WEEK: Week` (월~금 09:00~18:00·점심 12:30~13:30, 토·일 None)
  - `week_hours(db: Session, hospital_id: int) -> Week` — `hospital_hours`에 `state == "open"`이고 시간이 있는 행이 하나도 없으면 `FALLBACK_WEEK`. 있으면 행마다 `open`→`DayHours`, 그 밖(closed·unknown·행 없음)→`None`
  - `clinic_minutes(start: datetime, end: datetime, week: Week) -> int` — 한국 시간으로 [start, end) 중 진료시간(점심 제외)인 분. `start >= end`면 0. 최대 60일만 봄 (화면 `clinicMinutes`와 같음)
  - `is_clinic_time(ts: datetime, week: Week) -> bool`

- [ ] **Step 1: 실패하는 테스트**
```python
def test_clinic_minutes_same_day_skips_lunch():
    # 월 2026-11-30 KST 11:00 → 15:00, 점심 12:30~13:30 → 180분
    assert clinic_minutes(kst(2026,11,30,11), kst(2026,11,30,15), FALLBACK_WEEK) == 180
def test_clinic_minutes_overnight_and_weekend():
    # 금 17:00 → 월 10:00 = 금 60분 + 월 60분
    assert clinic_minutes(kst(2026,11,27,17), kst(2026,11,30,10), FALLBACK_WEEK) == 120
def test_clinic_minutes_before_open_and_reversed():
    assert clinic_minutes(kst(2026,11,30,7), kst(2026,11,30,9,30), FALLBACK_WEEK) == 30
    assert clinic_minutes(kst(2026,11,30,10), kst(2026,11,30,9), FALLBACK_WEEK) == 0
def test_week_hours_from_rows(db):  # demo_hospital + HospitalHours mon open 10:00~19:00 lunch 13:00~14:00, sat closed
    w = week_hours(db, h.id); assert w[0] == DayHours(time(10), time(19), (time(13), time(14))) and w[5] is None and w[2] is None
def test_week_hours_fallback_when_no_rows(db):
    assert week_hours(db, demo_hospital(db, 9003).id) == FALLBACK_WEEK
def test_is_clinic_time():
    assert is_clinic_time(kst(2026,11,30,10), FALLBACK_WEEK) and not is_clinic_time(kst(2026,11,30,12,45), FALLBACK_WEEK)
    assert not is_clinic_time(kst(2026,11,29,10), FALLBACK_WEEK)  # 일요일
```
(`kst(y,m,d,h,mi=0)` = `datetime(..., tzinfo=ZoneInfo("Asia/Seoul"))` 테스트 파일 안 도우미)

- [ ] **Step 2: 실행해서 실패 확인** — `uv run python -m pytest backend/tests/test_clinic_time.py -q` → ImportError
- [ ] **Step 3: `clinic_time.py` 구현** (분 단위로 하루씩: 그날 진료 구간 ∩ [start, end) − 점심 ∩ [start, end))
- [ ] **Step 4: 통과 확인** — 같은 명령 → 6 passed
- [ ] **Step 5: 커밋** — `[add] 대시보드 집계용 진료시간 기준 분 계산 (화면 clinicMinutes와 같은 규칙)`

### Task 2: `inflow`·`booking` 집계 + API

**Files:**
- Modify: `backend/src/modules/booking/analytics.py` (끝에 함수 추가)
- Modify: `backend/src/modules/booking/router_tenant.py` (라우트 2개 + 기간 도우미)
- Test: `backend/tests/test_analytics_tabs.py`

**Interfaces:**
- Consumes: Task 1 `week_hours`, `clinic_minutes`, `is_clinic_time`
- Produces:
  - `analytics.period(start: date | None, end: date | None, today: date, limit: int = 366) -> tuple[date, date]` — 기본값·검사(422) 공통, 기존 `summary`·`series` 라우트도 이걸 쓰게 바꿈
  - `analytics.inflow(db, tenant_id: uuid.UUID, start: date, end: date) -> dict` → `{"period", "languages": [{"lang","consults","bookings"}], "treatments": [{"treatment","consults","views": None}], "suppressed": [...]}` — 상담 많은 순
  - `analytics.booking(db, tenant_id, start, end) -> dict` → `{"period", "firstReply": {"medianMin","prevMedianMin","within1h","outsideHours","n"}, "cancelReasons": [{"reason","n"}], "rejectReasons": [{"reason","n"}], "repeatChanges": int, "preferredDays": [{"day","req","ok"}] (mon→sun 7개 항상), "suppressed": [...]}`
  - 라우트: `GET /tenant/analytics/inflow`, `GET /tenant/analytics/booking` (쿼리 `from`·`to`)
- 정의 (spec 5-1·5-2): 대상 = `created_at`이 기간 안인 우리 병원 요청. "예약/ok" = 그 요청에 `booking_events.to_status == "confirmed"`가 있음. 첫 응답 = min(첫 `replies.sent_at`, 첫 `booking_events.created_at` where `actor_type == "staff"`). `within1h`·`outsideHours`는 % 정수 반올림. 취소 사유 없음 → `"none"`. 반복 변경 = `to_status == "proposed"` 이벤트 2개 이상인 요청 수

- [ ] **Step 1: 실패하는 테스트** (도우미: `_tenant`, `_patient`, `_staff_headers`는 `test_booking_tenant.py`에서 import, 요청·이벤트는 모델로 직접 넣음)
```python
def test_inflow_languages_suppress_under_5(client, db):  # zh-TW 6건(그중 확정 2), ja 2건
    r = client.get("/api/v1/tenant/analytics/inflow?from=2026-11-01&to=2026-11-30", headers=h).json()
    assert {"lang": "zh-TW", "consults": 6, "bookings": 2} in r["languages"]
    assert {"lang": "ja", "consults": None, "bookings": None} in r["languages"] and "languages.ja" in r["suppressed"]
def test_inflow_only_my_tenant(client, db):  # 다른 tenant에 zh-TW 10건 → 우리 응답은 그대로
def test_inflow_kst_month_boundary(client, db):  # created_at UTC 2026-11-30T14:30 → 11월, 15:10 → 12월
def test_inflow_treatments_consults_and_null_views(client, db):
    assert r["treatments"][0] == {"treatment": "laser_toning", "consults": 6, "views": None}
def test_booking_first_reply_clinic_minutes(client, db):
    # 월 10:00 요청 → 11:30 병원 확정(staff) = 90분, 요청 3건 → median·n=3, within1h·outsideHours 비율
def test_booking_first_reply_null_under_3(client, db):
    assert r["firstReply"]["medianMin"] is None and r["firstReply"]["n"] == 2
def test_booking_reasons_repeat_and_days(client, db):
    assert {"reason": "none", "n": 1} in r["cancelReasons"] and {"reason": "fully_booked", "n": 1} in r["rejectReasons"]
    assert r["repeatChanges"] == 1 and [d["day"] for d in r["preferredDays"]] == ["mon","tue","wed","thu","fri","sat","sun"]
def test_preferred_days_skips_bad_slots(client, db):  # preferred_slots [] 와 ["not-a-date"] → 500 없이 빠짐
def test_analytics_tabs_auth(client, db):  # 토큰 없음 401, 환자 토큰 403, from>to 422
```
- [ ] **Step 2: 실패 확인** — `uv run python -m pytest backend/tests/test_analytics_tabs.py -q` → 404
- [ ] **Step 3: 구현** — 조회는 요청 1번 + 이벤트 1번 + 답장 1번(대상 요청 id IN)으로 가져와 파이썬에서 셈 (series와 같은 방식). 병원 진료시간은 `week_hours(db, tenant.hospital_id)` 한 번
- [ ] **Step 4: 통과 확인** — 같은 파일 통과 + `backend/tests/test_booking_tenant.py`(summary·series 회귀) 통과
- [ ] **Step 5: 커밋** — `[add] 대시보드 집계 API: 유입·관심(언어·진료항목)·상담·예약(첫 답변·사유·반복 변경·희망 요일)`

### Task 3: `revenue`·`share`·`aftercare` 집계 + API

**Files:**
- Modify: `backend/src/modules/booking/analytics.py`, `backend/src/modules/booking/router_tenant.py`
- Modify: `backend/src/modules/pageview/service.py` (전체 방문 수 함수)
- Test: `backend/tests/test_analytics_tabs.py` (이어서)

**Interfaces:**
- Consumes: Task 1, Task 2 `period`
- Produces:
  - `pageview.service.count_views_by_hospital(db, start: date, end: date) -> dict[int, int]` (병원 id → 방문 수, 내부 계산용 — 응답에 그대로 내보내지 않음)
  - `analytics.revenue(db, tenant_id, months: int, today: date) -> dict` → `{"months": [{"month": "YYYY-MM", "revenue": int, "count": int}]}` 오래된 달부터, 이번 달 포함 N개, 없는 달 0. 라우트 `GET /tenant/analytics/revenue?months=12` (1~24, 벗어나면 422)
  - `analytics.share(db, tenant_id, start, end, dept: str | None) -> dict` → `{"period", "dept": str | None, "views": float | None, "requests": float | None, "deptViews": float | None, "suppressed": [...]}` 소수 한 자리. 라우트 `GET /tenant/analytics/share?from&to&dept`
  - `analytics.aftercare(db, tenant_id, start, end) -> dict` → `{"period", "keywords": [{"tag","now","prev"}], "firstReply": {"avgMin": int | None, "n": int}, "suppressed": [...]}` 키워드는 `now` 많은 순. 라우트 `GET /tenant/analytics/aftercare`
- 정의: 매출 = `status == "paid"`인 우리 병원 요청의 `paid_amount` 합·건수, 달 = `confirmed_slot`의 한국 날짜. `share` 진료과 = `dept` 쿼리 → 없거나 우리 병원 진료과가 아니면 우리 병원 `hospital_departments` 중 코드 순 첫 번째. 사후관리 키워드 = 기간 안 `created_at`인 우리 병원 대화의 `tags` 글자별 수. 첫 답변 = 대화마다 첫 `sender == "patient"` 글 → 그 뒤 첫 `sender == "staff"` 글, `clinic_minutes` 평균(정수)

- [ ] **Step 1: 실패하는 테스트**
```python
def test_revenue_months_zero_filled(client, db):  # paid 10월 ₩500,000·₩300,000, 11월 ₩200,000, visited(미입력)는 제외
    m = client.get("/api/v1/tenant/analytics/revenue?months=3", headers=h).json()["months"]
    assert [x["month"] for x in m] == ["2026-09", "2026-10", "2026-11"] and m[1] == {"month": "2026-10", "revenue": 800000, "count": 2} and m[0]["revenue"] == 0
def test_share_ratio_only(client, db):  # 우리 9001 방문 10·다른 병원 30, 요청 우리 2·전체 8
    r = ...; assert r["views"] == 25.0 and r["requests"] == 25.0
    assert set(r) == {"period", "dept", "views", "requests", "deptViews", "suppressed"}  # 다른 병원 숫자 없음
def test_share_null_when_small(client, db):  # 전체 방문 29 → views None, "views" in suppressed
def test_share_unknown_dept_and_empty_platform(client, db):  # dept=zzz, 데이터 0 → 200, 값 None
def test_aftercare_keywords_and_first_reply(client, db):  # 11월 대화 2개(붓기·통역 / 붓기), 10월 1개(붓기)
    assert {"tag": "붓기", "now": 2, "prev": 1} in r["keywords"]
def test_aftercare_first_reply_null_under_3(client, db)
def test_revenue_months_range(client, db):  # months=0·25 → 422
```
- [ ] **Step 2: 실패 확인** → 404
- [ ] **Step 3: 구현**
- [ ] **Step 4: 통과 확인** — `test_analytics_tabs.py` 전체 + `test_page_views.py`
- [ ] **Step 5: 커밋** — `[add] 대시보드 집계 API: 월별 매출·플랫폼 비중(비율만)·사후관리(키워드·첫 답변)`

### Task 4: 시연 데이터 스크립트

**Files:**
- Create: `backend/scripts/seed_dashboard_demo.py`
- Test: `backend/tests/test_seed_dashboard_demo.py`

**Interfaces:**
- Produces (스크립트 안 함수, 테스트는 `importlib.util.spec_from_file_location`으로 불러옴):
  - `HOSPITALS = (9001, 9002, 9003, 9004)`, `EMAIL = "dash-demo-{n}@example.com"`, `VISITOR_PREFIX = "dashdemo"`, `SEED = 1130`
  - `build(db: Session, today: date, hospitals: tuple[int, ...] = HOSPITALS) -> dict[str, int]` — 먼저 `remove`, 그다음 넣고 commit. 반환: `{"patients","requests","paid","cancelled","rejected","replies","threads","page_events"}`
  - `remove(db: Session) -> int` — `EMAIL` 환자와 그 요청·이벤트·답장·질문·동의·사후관리·알림, `visitor_key LIKE 'dashdemo%'` 방문 기록 삭제
  - `main()` — `--dry-run`(넣고 숫자 출력 뒤 rollback), `--remove`, 기본은 넣기
- 내용 (spec 7절): 최근 12개월 월마다 9001 14~22건·나머지 4~9건, 흐름 순서대로 `booking_events`(요청 → 시간 제안 0~2번 → 확정 → 방문 → 결제 / 환자 취소(사유 `CANCEL_REASONS`) / 병원 거절(`REJECT_REASONS`) / 미방문). 희망 요일 토·금 많음, 언어 zh-TW > en > vi > zh-CN > ja. 결제 금액은 진료항목별 범위(예: laser_toning 15만~60만, botox 10만~40만, filler 30만~120만, acne_scar 40만~150만, melasma 30만~100만) 1만 원 단위, 수단 card·cash·transfer·other. 답장 `sent_at` = 진료시간 안 20분~6시간 뒤. 방문 완료의 30%에 사후관리 대화(태그 `붓기`·`재방문 일정`·`통역`·`비용 설명`·`안내 부족`·`붉은기` 중 1~2개, 환자 글 + 한국어 번역 + 병원 답). 방문 기록 최근 60일 병원마다 하루 3~25명. 동의 `privacy`(+글 있으면 `overseas_transfer`). 처리 전(대기·시간 제안)은 병원당 최근 요청 2건까지만, 나머지 이번 달 요청은 확정·거절로 끝냄. 알림 안 만듦. 가상 병원 tenant가 없으면 그 병원은 건너뜀

- [ ] **Step 1: 실패하는 테스트**
```python
def test_build_twice_same_counts_and_remove(db):  # demo tenant 9001·9002 만들고
    a = seed.build(db, date(2026, 11, 30), (9001, 9002)); b = seed.build(db, date(2026, 11, 30), (9001, 9002))
    assert a == b and a["paid"] > 0 and a["page_events"] > 0
    assert seed.remove(db) > 0 and db.query(Patient).filter(Patient.email.like("dash-demo-%")).count() == 0
def test_build_only_demo_hospitals_and_leaves_others(db):  # 실제 병원(is_demo False) tenant의 요청 1건은 그대로, 그 병원엔 아무것도 안 들어감
def test_build_open_requests_at_most_2_and_no_notifications(db):
def test_build_no_kr_or_ko(db):  # nationality != "KR", lang != "ko"
```
- [ ] **Step 2: 실패 확인** → 파일 없음
- [ ] **Step 3: 구현** (`random.Random(SEED)` 하나로 순서대로 → 같은 결과. 시각은 `today` 기준 상대값)
- [ ] **Step 4: 통과 확인** — 테스트 파일 + 백엔드 전체
- [ ] **Step 5: 문서** — 계약 변경 이력(3-1 API 5개), `dashboard-integration.md` 3-1 표에 상태 ✅, 결정 42(A 묶음 정의·소표본 3건 기준·첫 답변 정의), 작업 기록 A, 설계 문서·이 계획 같이 커밋
- [ ] **Step 6: 커밋·push** — `[add] 대시보드 시연 데이터 스크립트 (가상 병원 12개월, 넣기·지우기, 같은 결과)` → `git push -u origin backend-A-dashboard-analytics`

### Task 5: 공용 DB에 시연 데이터

- [ ] **Step 1:** `uv run --no-sync python backend/scripts/seed_dashboard_demo.py --dry-run` (루트 `.env`의 공용 DB) → 숫자 출력, 사용자에게 보여 줌
- [ ] **Step 2:** 실행 (`--dry-run` 없이) → Supabase SQL로 9001 월별 결제·요청 수 확인, 처리 전 요청 병원당 확인
- [ ] **Step 3:** 작업 기록에 "공용 DB에 넣음 (숫자)" 한 줄 → 커밋·push

### Task 6: 화면 API 훅·라벨

**Files:**
- Create: `apps/web-platform/src/dashboard/features/analytics/analyticsApi.ts`
- Modify: `apps/web-platform/src/dashboard/features/analytics/bookingShared.tsx` (라벨 추가)

**Interfaces:**
- Produces:
  - 타입 `InflowRes`, `BookingRes`, `AftercareRes`, `RevenueRes`, `ShareRes` (Task 2·3 응답 그대로)
  - `useAnalytics<T>(path: string | null): { data: T | null; failed: boolean }` — `staffGet(path, { first: false })`, `ok` 아니면 `failed`, 401은 `useStaffExpired()`의 만료 처리, `path`가 null이면 안 부름. 미리보기(`isStaffPreview()`)면 부르지 않고 `data: null`
  - `monthRange(): string` → `from=YYYY-MM-01&to=오늘` (한국 날짜, `todayKst`)
  - `bookingShared.tsx`: `CANCEL_REASON: Record<string,string>` (schedule 일정 변경 · cost 비용 · interpreter 통역 · transport 교통 · other_hospital 다른 병원 선택 · other 기타 · none 미응답), `DAY_KO: Record<string,string>` (mon 월 … sun 일), `TRT`에 없는 코드는 코드 그대로
- [ ] **Step 1:** 작성 후 `node node_modules/typescript/bin/tsc --noEmit -p tsconfig.json` 통과
- [ ] **Step 2: 커밋** — `[add] 대시보드 집계 API 훅·라벨`

### Task 7: 카드 9곳 연결

**Files (Modify, `apps/web-platform/src/dashboard/features/analytics/`):** `tabs/InflowTab.tsx`(언어별·진료항목), `tabs/BookingTab.tsx`(첫 답변·사유·희망 요일), `BookingStatusTiles.tsx`(반복 변경), `tabs/AftercareTab.tsx`(키워드), `AftercareStatusTiles.tsx`(평균 첫 답변), `tabs/ReceiptTab.tsx`(월별 매출 rows), `HomeExtraCards.tsx`(`PlatformShareCard` — `dept` 넘김), `sample.ts`(안 쓰는 상수 삭제)

**Interfaces:** Consumes Task 6 전부
- 카드 규칙: 받는 중 "…", `failed`면 카드 안 "불러오지 못했어요" (예시값으로 되돌리지 않음), 배지 `example` → `live`. 값 `null` → 언어 칸 "5 미만", 평균·비율 "집계 전". 진료항목 카드의 조회 칸은 "집계 전 (C)". 문구의 예시 해석 문장("인스타그램은…", "토요일에 신청이 몰리는데…")은 실제 값과 안 맞으면 지우거나 값으로 만든 문장으로
- 미리보기(`?preview=1`, 토큰 없음)는 지금처럼 예시값 + 배지 예시
- [ ] **Step 1:** 카드별로 고친 뒤 `tsc --noEmit` 통과
- [ ] **Step 2: 404 확인** — 새 API가 없는 서버(`origin/main` 서버)에 붙여도 카드 9곳이 "불러오지 못했어요"로만 나오고 다른 카드는 그대로 (Review Focus 5)
- [ ] **Step 3:** `tsc -b`·`vite build` 통과
- [ ] **Step 4: 커밋** — 카드 묶음별 2~3개 커밋 (`[update] 대시보드 상담·예약 탭 집계 카드를 실제 값으로` 등)

### Task 8: 로컬 확인·push
- [ ] **Step 1:** `.claude/launch.json`에 두 브랜치용 서버 → 로컬 크롬, 가상 병원 9001 직원 로그인은 **사람이** (`docs/시나리오.md`)
- [ ] **Step 2:** 카드 9곳 숫자가 Supabase SQL로 센 값과 같은지 (언어별·월별 매출·반복 변경 각 1개 이상 대조), 콘솔 오류 없음, 스크린샷
- [ ] **Step 3:** 작업 기록·`docs/코드-점검-2026-11-30.md`에 결과 → `git push -u origin frontend-dashboard-analytics`, 서버 브랜치 push
