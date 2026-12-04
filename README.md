# 메디대구 (MediDaegu)

> **대구 지역 의료기관과 외국인 환자를 연결하는 AI 기반 의료관광·환자 유치 플랫폼**
> 외국인 환자는 자기 언어로 병원을 찾고, 상담 예약부터 방문 후 관리까지 한 곳에서 이용합니다. 입점 병원은 대시보드로 유치 현황과 환자 반응을 확인합니다.

AX Native Bootcamp Local 모듈 · **AXA (데이터 2팀)** · 트랙 AX 데이터·서비스 · 지역 대구

**서비스** https://axa-tqse.vercel.app · **바로 가기** [주요 기능](#2-핵심-기능) · [실행 방법](#8-실행-방법) · [팀원과 역할](#10-팀원과-역할) · [설계도 PDF](https://github.com/k-1026/AXA/blob/research-data/%EB%B0%9C%ED%91%9C/%EC%84%A4%EA%B3%84%EB%8F%84/%EB%A9%94%EB%94%94%EB%8C%80%EA%B5%AC-%EC%84%A4%EA%B3%84%EB%8F%84.pdf)

---

## 1. 프로젝트 소개

| 항목 | 내용 |
|---|---|
| 정체성 | AI 기반 의료관광·환자 유치 플랫폼 |
| AXA의 역할 | 메디대구를 운영하며 외국인 환자와 대구 입점 병원을 연결하고 유치 과정을 지원 |
| 유치업 형태 | **직접 유치사업자 등록** 또는 **등록 유치업체와 제휴** — 두 경로 모두 검토 중 |
| 전제 | 서비스는 "등록 유치사업자" **가정**으로 설계·시연합니다. 등록해도 남는 규칙(국내 거주 외국인 유치 금지, 의료 판단 금지, 수수료 상한, 민감정보 별도 동의)은 화면에서 지킵니다 |
| 규제 검토 | 규제샌드박스 적용 가능성(신속확인 우선)과 유치 요건을 함께 검토 |

## 2. 핵심 기능

| 기능 | 내용 | 쓰는 사람 |
|---|---|---|
| **AI 챗봇** | 다국어로 병원 정보·이용 절차를 안내하고 상담 예약으로 연결 (병원 탐색·추천, 가격, 절차 Q&A) | 환자 |
| **상담 예약** | 희망 병원·일정·언어·문의 내용을 입력해 상담 신청 → 병원이 확인·확정 | 환자 → 병원 |
| **사후관리** | 방문 후 병원과 채팅, AI가 대화 요약·주요 키워드를 정리해 병원의 후속 대응·개선에 활용 | 환자 ↔ 병원 |
| **회원가입 구분** | 외국인 환자 / 입점 병원의 가입 절차·이용 권한 구분 | 공통 |
| **입점 병원 대시보드** | 문의·예약 현황, 언어별 수요, 관심 진료과목, 사후관리 문의 시각화 | 병원 |
| **마이페이지** | 상담 예약 내역·진행 상태·사후관리 대화 확인 | 환자 |
| **관리자 페이지** | 병원 입점 승인, 회원 등급·월 수수료 확인, 변경 기록 | 운영팀 |

- 함께 제공: 병원 찾기(지도·필터), 병원 상세(공공데이터 진료시간·출처·확인일), 가격 가이드(공공 비급여 기준 지역 가격 범위), 6개 언어(한국어·영어·일본어·중국어 간체·번체·베트남어)
- 하지 않는 것: 진단·시술 효과·부작용 판단, 국내 거주 외국인 유치, 병원 대신 예약 확정, 이벤트가·후기·순위

## 3. 누구를 위한 서비스인가

| | 미용·외래 (피부·성형·안과) | 치료·검진 (내과·검진·중증) |
|---|---|---|
| **단기 방문 (해외 거주)** | **1순위** — 대만 등 단기 방문객. 챗봇 → 상담 예약 → 사후관리 | 2단계 |
| **국내 거주 (외국인등록)** | 정보 열람만 | 정보 열람만 |

- 돈을 내는 쪽: **입점 병원 (등록 외국인환자 유치의료기관)**

## 4. 수익 모델

**요금안 v4 — 등급형 회원 (11/18 팀 결정, 최종)** · 금액은 가정값

| 등급 | 회원비 | 체결 진료 수수료 (결제 확인된 진료비 × 요율, 월 정산) | 쓰는 기능 |
|---|---|---|---|
| **기본 회원** | **무료** | **13%** | 모든 기능 (두 등급 같음) |
| **프리미엄 회원** | 연 **₩1,800,000** | **8%** | 모든 기능 (두 등급 같음) |

- 기능은 두 등급이 똑같고 회원비·수수료율만 다름 · 진료비 월 300만 원(1건 73만 원이면 약 4건)을 넘으면 병원엔 프리미엄이 이득 · 보조 수익: 광고 배너 (비의료 일반 광고주)

- 수수료는 고시 상한 안에서만: 진료비의 의원 30%·병원 20%·상급종합병원 15% 이하
- 기본 13%는 상한 안. 프리미엄은 월 1건(73만 원)이면 8% + 회원비 20.5% = 28.5%라 의원 30% 안 → **환자 0명인 달의 프리미엄 회원비가 상한 계산에 합산되는지는 미확인** → 합산된다고 보고 넘는 만큼 회원비에서 빼는 안전장치를 두고(0건인 달은 회신 전까지 받지 않음), 출시 전 복지부·진흥원 질의로 확인
- 상세: [bm/요금안-or-검토.md](bm/요금안-or-검토.md) 결정 v4 · [bm/revenue_platform.md](bm/revenue_platform.md) (1건 73만 원 기준 손익분기: 기본만 월 31건 · 프리미엄만 7곳 / 팀 4명 파트타임 인건비 포함 시 41건 · 9곳 — [기준 정리](https://github.com/k-1026/AXA/blob/research-data/bm/%EC%86%90%EC%9D%B5%EB%B6%84%EA%B8%B0-%EA%B8%B0%EC%A4%80-%EC%A0%95%EB%A6%AC-2026-11-30.md)) · [docs/subscription-plans.md](docs/subscription-plans.md), [valuechain/step0_대상정의.md](valuechain/step0_대상정의.md), [research/company/병원과금-비교.md](research/company/병원과금-비교.md)

## 5. 왜 대구인가

| 근거 | 내용 | 출처 |
|---|---|---|
| 성장 | 2025년 대구 외국인 환자 19,243명, 전년 대비 +31.4% | 진흥원 보고서 표 2.13 · 복지부 보도자료 |
| 1순위 고객 | 대구 대만 환자 249명 → 1,495명 (+500.4%) | 진흥원 보고서 |
| 수도권 편중 | 정부가 스스로 적은 한계 1번 "특정 진료과·수도권 편중" | 복지부 2026년 시행계획 22쪽 |
| 정보 공백 | 메디컬코리아에서 대구 등록 병원 중 상세 정보 7곳, 진료시간·가격 없음 | 메디컬코리아 '외국인 자주 찾는 병원' 대구 7곳 (2026-11-18 확인) |
| 경쟁 공백 | 외국인용 플랫폼(강남언니 UNNI 등)은 서울 중심, 진료시간·가격 **출처**를 내세우는 곳 없음 | [research/company/](research/company/) |

## 6. 산업 안에서의 위치

- 산업: **의료관광(외국인환자 유치) 산업의 "유치·중개" 층** — 의료 서비스·관광·헬스케어 플랫폼이 겹치는 자리
- 산업 7단계(수요 → 정보·비교 → 상담·유치 → 비자·이동 → 진료·체류 → 정산 → 사후) 중 **정보·비교와 상담·유치가 핵심**, 사후에 한 발
- 우선 기회: **공공데이터 진료시간·가격 + 출처·확인일** (진료시간 채움 26.1% → 빈칸 채우기가 먼저)
- 분석 전체: [valuechain/](valuechain/README.md) (STEP 0~5), 기업 원페이지: [research/company/](research/company/)

## 7. 저장소 구조

```
apps/
└── web-platform/     환자용 웹 + 입점 병원 대시보드(/dashboard) + 관리자 페이지(/admin) (React + TS, Vite, 포트 5173 하나) — 챗봇·병원 찾기·상담 예약·마이페이지·사후관리
backend/              FastAPI — 인증·병원·예약(booking)·병원 계정(tenant)·사후관리
ai/
├── llm/              LLM 클라이언트 (모든 LLM 호출은 여기로만), safety
├── agent/            챗봇 오케스트레이터·도구·평가
└── chatbot/          문서 검색(RAG)
data/                 raw → interim → processed, etl/ (심평원·메디컬코리아·수성구 데이터)
packages/shared-types FastAPI OpenAPI → TS 타입
research/             리서치 노트 (의료관광·기술·company)
valuechain/           산업 구조·밸류체인 분석
subject/  docs/       기획(plan.md)·규칙(compliance.md)·백엔드 문서
발표/                  진행 발표 자료
```

### 브랜치

| 브랜치 | 용도 |
|---|---|
| `main` | 합쳐진 결과 |
| `frontend`, `frontend-*` | 환자 웹 |
| `backend`, `backend-A-*`, `backend-B-*` | 백엔드 (A: 환자·인증, B: 병원·예약) |
| `ai` | 챗봇·에이전트 |
| `research-data` | 리서치·데이터 |
| `presentation*` | 발표 자료 |

## 8. 실행 방법

챗봇·예약까지 쓰려면 **백엔드(8000)와 웹(5173)을 둘 다** 켭니다. 필요한 것: [Node.js](https://nodejs.org) 18 이상, [uv](https://docs.astral.sh/uv/) (Python 3.12는 uv가 맞춰 줌). 아래는 **내 컴퓨터의 SQLite와 가상 데이터**로 실행하는 방법입니다. Supabase는 없어도 됩니다.

**1) 처음 한 번: 설치와 가상 데이터** (저장소 맨 위에서)

```bash
uv sync
cp .env.example .env      # JWT_SECRET에 `openssl rand -hex 32` 결과를 넣기 (필수)

uv run python backend/scripts/seed_demo.py                                                 # 로컬 DB 만들기
uv run --env-file data/dev/dashboard.env python backend/scripts/load_hospitals.py          # 병원 공공데이터 넣기
uv run --env-file data/dev/dashboard.env python backend/scripts/seed_demo_shared.py        # 가상 병원·시연 계정
```

- `--env-file data/dev/dashboard.env`를 빼면 `.env`의 `DATABASE_URL`(팀 공용 DB)에 들어가니 꼭 붙이기
- 시연용 환자·병원 직원 계정과 비밀번호는 `data/dev/demo_accounts.txt`에 만들어짐 (git에 안 올라감)

**2) 백엔드** (터미널 1)

```bash
uv run --env-file data/dev/dashboard.env python -m uvicorn main:app --app-dir backend/src --port 8000
```

API 문서: http://localhost:8000/docs

**3) 웹** (터미널 2)

```bash
cd apps/web-platform
npm install
npm run dev
```

| 화면 | 주소 | 로그인 |
|---|---|---|
| 환자 웹 | http://localhost:5173 | 환자 계정 |
| 병원 대시보드 | http://localhost:5173/dashboard | 병원 직원 계정 |
| 관리자 페이지 | http://localhost:5173/admin | `.env`의 `ADMIN_EMAIL`·`ADMIN_PASSWORD_HASH`를 채워야 열림 |

- **챗봇·번역·AI 초안**은 `.env`에 LLM 키가 하나 이상 있어야 동작 (`OPENROUTER_API_KEY` · `NEMOTRON_API_KEY` · `GEMINI_API_KEY`). 없어도 나머지 화면은 열림
- 테스트: `uv run python -m pytest`
- `.env`는 커밋하지 않음 · 시연은 **가상 병원·가상 환자 데이터만** 사용
- 그 밖의 백엔드 규칙: [backend/AGENTS.md](backend/AGENTS.md) · 배포: [docs/deploy-vercel.md](docs/deploy-vercel.md)
- Windows에서 서버가 켜질 때 psycopg(DB 드라이버) 오류가 나면, 같은 터미널에서 `$env:PSYCOPG_IMPL="python"`(PowerShell) 또는 `set PSYCOPG_IMPL=python`(cmd)을 먼저 실행한 뒤 다시 켜기

**Supabase(PostgreSQL)에 연결해 실행할 때** — 1)·2) 대신

`.env`의 `DATABASE_URL`에 Supabase 주소를 넣고, 저장소 맨 위에서 실행합니다. 웹은 3)과 같습니다 (백엔드 주소를 바꾸려면 `apps/web-platform/.env.example`을 `.env.local`로 복사해 `VITE_API_URL` 수정).

```bash
uv sync                                                  # 처음 한 번
uv run alembic -c backend/alembic.ini upgrade head       # DB 테이블 (처음·마이그레이션 추가 때)
uv run python backend/scripts/load_hospitals.py          # 병원 목록 적재 (처음 한 번)
uv run python -m uvicorn main:app --app-dir backend/src --reload --port 8000
```

## 9. 일정

| 날짜 | 내용 |
|---|---|
| 11/2 · 11/3 · 11/4 | 지역 자산 인벤토리 · 페르소나 · 스토리보드 |
| 11/9 | 진행 발표 |
| 11/10 | 산업 구조·밸류체인 분석 (STEP 0~5) |
| 그 사이 | 진행 발표 계속 |
| **12/4** | **최종 발표 · 전체 완료** — 시연: 챗봇으로 병원 찾기 → 상담 예약 → 병원 확정 → 방문 후 사후관리 |

## 10. 팀원과 역할

| 팀원 (GitHub) | 역할 | 맡은 일 |
|---|---|---|
| [carryplz](https://github.com/carryplz) | 풀스택·AI 개발 리드 | 웹·백엔드·챗봇 개발, 통합·배포 |
| [seoy187](https://github.com/seoy187) | **프론트엔드 리드** · 사업 분석 | 병원 대시보드·관리자 페이지 등 화면 개발, 운영 기능 개발, 사업 분석·시뮬레이션 |
| [12seok08-lab](https://github.com/12seok08-lab) | 발표·BM 기획 · 프론트엔드 | 발표·BM 기획, 병원 정보 필터·가격 가이드·메인 화면 등 화면 개발 |
| [dkdldjswm419-cpu](https://github.com/dkdldjswm419-cpu) | 마케팅·UX 콘텐츠 | 마케팅·UX 콘텐츠, 지도·가이드 개발 |

- 공개 저장소이므로 팀원 실명·개인정보는 올리지 않습니다

## 11. 협업 규칙

- 작업 전 pull, 의미 있는 변경 1개 단위로 커밋하고 바로 push
- 각자 맡은 폴더·파일에서 작업, 공용 파일(`README.md`, `CLAUDE.md`, `subject/subject.md`)은 팀에 알린 뒤 수정
- 리서치 노트는 맨 아래에 출처(URL · 등급 · 기준 시점 · 확인일). 출처 없는 숫자는 쓰지 않고 "미확인"
- `.env`·API 키·실제 환자 정보는 커밋 금지

## 문서 지도

| 문서 | 내용 |
|---|---|
| [CLAUDE.md](CLAUDE.md) · [AGENTS.md](AGENTS.md) | AI 도구용 팀 지침 |
| [subject/plan.md](subject/plan.md) | 화면 흐름·에이전트 설계·결정 사항 (12절이 최신 방향) |
| [docs/](docs/) | 규제 원칙(compliance), 백엔드 계획·계약·결정 |
| [research/의료관광/](research/의료관광/) | 규제·정책·데이터·경쟁 서비스 조사 |
| [valuechain/](valuechain/README.md) | 산업 구조·밸류체인 분석 |

## 출처

| 내용 | 출처 | 등급 | 기준 시점 | 확인일 |
|---|---|---|---|---|
| 대구 외국인 환자 19,243명·+31.4% | 한국보건산업진흥원 「2025년 외국인환자 유치실적 통계분석 보고서」 표 2.13 https://www.khidi.or.kr/board?menuId=MENU00093 · 보건복지부 보도자료 https://www.mohw.go.kr/board.es?mid=a10503010100&bid=0027&act=view&list_no=1490280 | 통계 · 공식 | 2025 | 2026-10-28 |
| 대만 환자 +500.4% | 같은 보고서 (research/의료관광/상위-데이터-확장-조사.md) | 통계 | 2025 | 2026-10-28 |
| 수도권 편중·수수료 상한 | 보건복지부 「2026년 의료 해외진출 및 외국인환자 유치 지원 시행계획」 https://www.mohw.go.kr/board.es?mid=a10401000000&bid=0008&act=view&list_no=1490739 · 외국인환자 유치 수수료율 통합 고시 제3조 | 공식 | 2026 | 2026-11-09 |
| 메디컬코리아 대구 현황 | https://www.medicalkorea.or.kr/en/registeredhospitals (research/의료관광/메디컬코리아-대구-비교.md) | 공식 | 2026-10 | 2026-10-30 |
| 진료시간 채움 26.1% | 심평원 의료기관별상세정보서비스 수집 결과 (subject/subject.md) | 공식 | 2026-10-28 | 2026-10-28 |
| 방향성 | 팀 방향성 글 (2026-11-10), subject/plan.md 12절 | 팀 내부 | 2026-11-10 | 2026-11-10 |
