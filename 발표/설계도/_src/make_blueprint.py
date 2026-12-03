"""메디대구 전체 설계도 5쪽 (A4 가로) → HTML · PDF.
실행: python make_blueprint.py   (Google Chrome 필요)
결과: 발표/설계도/메디대구-설계도.html · 메디대구-설계도.pdf
내용 기준: origin/main 커밋 BASE의 코드. 코드가 바뀌면 글과 BASE를 같이 고친다.
좌표 단위: 한 쪽 = 1400 x 990 (A4 가로 비율), 글자 14 = 인쇄 약 8.4pt
"""
import pathlib
import subprocess

OUT = pathlib.Path(__file__).resolve().parents[1]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
BASE, DATE = "bd39405", "2026-12-03"
TOTAL = 5

CSS = """
@page { size: A4 landscape; margin: 0 }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact }
html, body { margin: 0; background: #fff }
body { font-family: "Apple SD Gothic Neo", "Pretendard", "Noto Sans KR", "Malgun Gothic", sans-serif; color: #172b4d; word-break: keep-all }
.sheet { width: 297mm; height: 209.8mm; overflow: hidden; break-after: page; position: relative }
.sheet:last-child { break-after: auto }
.pg { width: 1400px; height: 989px; position: relative; zoom: .8018 }
@media screen { body { background: #e9edf3 } .sheet { margin: 16px auto; background: #fff } }
.abs { position: absolute }
.hd { left: 48px; top: 34px; right: 48px; display: flex; align-items: baseline; gap: 16px }
.hd b { font-size: 34px; letter-spacing: -.02em } .hd span { font-size: 18px; color: #4a5b75 }
.hd i { font-style: normal; font-size: 34px; font-weight: 800; color: #1f6feb }
.ft { left: 48px; right: 48px; bottom: 20px; font-size: 13px; color: #5b6a80; display: flex; justify-content: space-between; border-top: 1px solid #d7dce3; padding-top: 8px }
.bx { border: 1.5px solid #c3ccd9; border-radius: 8px; background: #fff; padding: 9px 12px; font-size: 15px; line-height: 1.42; color: #3a4a63; display: flex; flex-direction: column; justify-content: center }
.bx h4 { margin: 0 0 2px; font-size: 17px; line-height: 1.3; color: #172b4d }
.bx.c, .c { text-align: center } .bx.t { justify-content: flex-start }
.zone { border-radius: 12px; background: #f3f6fa; border: 1.5px solid #d7dce3 }
.blue { border-color: #1f6feb; background: #eef4fe } .green { border-color: #15803d; background: #edf8f0 }
.vio { border-color: #7c3aed; background: #f5f0fe } .amb { border-color: #c2620c; background: #fef4e9 }
.red { border-color: #c81e1e; background: #fdeeee } .plan { border-style: dashed; border-color: #7a8699; background: #fff }
.solid { background: #1f6feb; border-color: #1f6feb; color: #e8f0fe } .solid h4 { color: #fff }
.lab { font-size: 15px; font-weight: 700; color: #4a5b75 } .h { font-size: 19px; font-weight: 800 }
.tag { font-size: 14px; line-height: 1.25; background: #fff; padding: 1px 5px; font-weight: 600; transform: translate(-50%, -50%); white-space: nowrap; text-align: center }
table { border-collapse: collapse; width: 100%; font-size: 15px; line-height: 1.4 }
td, th { border-bottom: 1px solid #d7dce3; padding: 6px 10px; text-align: left; vertical-align: top } th { font-size: 14px; color: #4a5b75 }
td:first-child { font-weight: 700; white-space: nowrap }
.leg { display: flex; gap: 18px; font-size: 14px; color: #4a5b75; align-items: center } .leg i { display: inline-block; width: 18px; height: 13px; border: 1.5px solid; border-radius: 3px; margin-right: 6px; vertical-align: -2px }
code { font-family: Menlo, monospace; font-size: .88em }
"""
COL = {"b": "#1f6feb", "g": "#15803d", "v": "#7c3aed", "a": "#c2620c", "k": "#5b6a80", "r": "#c81e1e"}


class Page:
    def __init__(self, no, title, lede, src):
        self.no, self.title, self.lede, self.src = no, title, lede, src
        self.html, self.svg, self.tags = [], [], []

    def box(self, x, y, w, h, title="", text="", cls=""):
        t = f"<h4>{title}</h4>" if title else ""
        self.html.append(f'<div class="abs bx {cls}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">{t}{f"<div>{text}</div>" if text else ""}</div>')

    def zone(self, x, y, w, h, cls=""):
        self.html.append(f'<div class="abs zone {cls}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"></div>')

    def text(self, x, y, w, s, cls="lab", style=""):
        self.html.append(f'<div class="abs {cls}" style="left:{x}px;top:{y}px;width:{w}px;{style}">{s}</div>')

    def arrow(self, pts, c="k", label="", at=None, dash=False, both=False, head=True, w=2):
        d = "M" + " L".join(f"{a} {b}" for a, b in pts)
        self.svg.append(f'<path d="{d}" fill="none" stroke="{COL[c]}" stroke-width="{w}" stroke-linejoin="round"'
                        + (' stroke-dasharray="6 5"' if dash else "") + (f' marker-end="url(#m{c})"' if head else "")
                        + (f' marker-start="url(#m{c})"' if both else "") + "/>")
        if label:
            if at is None:
                at = ((pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2)
            self.tags.append(f'<div class="abs tag" style="left:{at[0]}px;top:{at[1]}px;color:{COL[c]}">{label}</div>')

    def render(self):
        mk = "".join(f'<marker id="m{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{v}"/></marker>' for k, v in COL.items())
        return (f'<section class="sheet"><div class="pg">'
                f'<div class="abs hd"><i>{self.no}</i><b>{self.title}</b><span>{self.lede}</span></div>' + "".join(self.html)
                + f'<svg class="abs" style="left:0;top:0" width="1400" height="989" viewBox="0 0 1400 989"><defs>{mk}</defs>{"".join(self.svg)}</svg>'
                + "".join(self.tags)
                + f'<div class="abs ft"><span>메디대구 설계도 · 팀 AXA · {DATE} · 코드 기준 main {BASE}</span><span>{self.src}</span><span>{self.no} / {TOTAL}</span></div></div></section>')


LEGEND = ('<div class="leg"><span><i style="border-color:#1f6feb;background:#eef4fe"></i>환자 쪽</span><span><i style="border-color:#15803d;background:#edf8f0"></i>병원 쪽</span>'
          '<span><i style="border-color:#7c3aed;background:#f5f0fe"></i>AI</span><span><i style="border-color:#c3ccd9;background:#fff"></i>시스템</span><span><i style="border-color:#7a8699;border-style:dashed"></i>계획 (아직 안 만듦)</span></div>')


# ------------------------------------------------------------------ 1. 전체
def p1():
    p = Page(1, "전체 설계도", "대구 의료기관과 외국인 환자를 연결하는 AI 기반 의료관광 플랫폼, 메디대구", "근거: README.md · docs/compliance.md · bm/요금안-or-검토.md")
    facts = [("문제", "외국인은 대구 병원을 고를 근거가 없다", "대구 등록 병원 161곳 중 정부 사이트에 상세 정보가 있는 곳은 7곳. 공공데이터에 월요일 진료시간이 있는 병원은 26.1%뿐"),
             ("대상", "해외에 사는 외국인 환자, 먼저 대만", "미용·외래로 짧게 방문하는 사람. 국내 거주 외국인은 정보만 볼 수 있음"),
             ("해결", "찾기 → 묻기 → 예약 → 사후관리를 한 곳에서", "6개 언어로 안내하고, 등록 병원의 진료시간 159곳(98.8%)을 출처와 함께 채움")]
    for i, (k, t, d) in enumerate(facts):
        p.text(48 + i * 442, 100, 420, f'<div style="color:#1f6feb;font-weight:800;font-size:15px">{k}</div><div class="h">{t}</div><div style="font-size:15px;line-height:1.42;color:#3a4a63;margin-top:3px">{d}</div>', "")
    # 사람
    p.box(48, 330, 190, 210, "외국인 환자", "자기 언어로 병원을 찾고 물어봄<br><br>예약 요청은 <b>환자가 직접</b> 보냄", "blue c")
    p.box(1162, 330, 190, 210, "대구 입점 병원", "외국인환자 유치 등록 의료기관<br><br>예약 시간은 <b>병원이</b> 정함", "green c")
    # 플랫폼
    p.zone(400, 228, 600, 480)
    p.text(400, 239, 600, "메디대구 플랫폼", "h c")
    p.box(420, 274, 272, 130, "환자 웹", "병원 지도·정보 · 가격 가이드<br>챗봇 · 상담/예약<br>사후관리 · 마이페이지", "blue c")
    p.box(708, 274, 272, 130, "병원 대시보드", "요청함·캘린더 · 유입 분석<br>사후관리 · 진료·결제 확인<br>마이 병원", "green c")
    p.box(420, 448, 560, 62, "서버 (API)", "로그인 · 동의 · 예약 상태 · 알림 · 권한 확인", "c")
    p.box(420, 554, 272, 134, "AI", "챗봇: 도구로 찾아서 답함<br>병원 쪽: 번역 · 답장 초안 · 대화 요약", "vio c")
    p.box(708, 554, 272, 134, "데이터베이스", "병원 정보 · 계정과 동의<br>예약과 이력 · 대화", "c")
    for x in (556, 844):
        p.arrow([(x, 404), (x, 448)], both=True)
        p.arrow([(x, 510), (x, 554)], both=True)
    p.arrow([(238, 388), (400, 388)], "b", "질문 · 예약 요청", (319, 370))
    p.arrow([(400, 480), (238, 480)], "b", "출처 붙은 정보<br>병원 답장 · 알림", (319, 508))
    p.arrow([(1000, 388), (1162, 388)], "g", "예약 요청서<br>(한국어 번역)", (1081, 362))
    p.arrow([(1162, 480), (1000, 480)], "g", "확정 · 제안 · 거절<br>답장", (1081, 508))
    # 운영, 데이터
    p.box(48, 600, 290, 108, "운영팀 (관리자 페이지)", "병원 입점 승인 · 회원 등급 관리<br>수수료 계산 확인", "c")
    p.arrow([(338, 654), (400, 654)])
    p.box(1062, 600, 290, 108, "공공데이터 + 직접 채움", "심평원 · 보건산업진흥원 · 메디컬코리아<br>빈칸만 직접 확인, 출처·확인일 기록", "c")
    p.arrow([(1062, 654), (1000, 654)])
    # 아래
    p.text(48, 738, 400, "돈의 흐름", "h")
    p.box(48, 770, 640, 96, "병원이 내는 체결 수수료 (가정값)", "기본 회원: 회원비 무료 + <b>13%</b> &nbsp;·&nbsp; 프리미엄 회원: 연 180만 원 + <b>8%</b><br>방문을 마치고 결제가 확인된 진료비에만 매김. 환자에게는 받지 않음", "t", )
    p.text(712, 738, 400, "지금 어디까지 만들었나", "h")
    p.box(712, 770, 312, 96, "동작함", "찾기부터 사후관리까지 전체 흐름<br>예약은 시연용 <b>가상 병원 4곳</b>만 받음", "t")
    p.box(1040, 770, 312, 96, "계획", "유치사업자 등록 뒤 실제 병원 입점,<br>수수료 청구·결제 기능", "plan t")
    p.text(48, 900, 800, LEGEND, "")
    return p


# ------------------------------------------------------------------ 2. 서비스 흐름
def p2():
    p = Page(2, "서비스 흐름", "단계마다 누가 무엇을 하나. 요청은 환자가 보내고, 시간은 병원이 정한다", "근거: booking/service.py TRANSITIONS · booking/router_patient.py · notification/reminders.py")
    X0, W, G = 150, 184, 16
    lanes = [("환자", "blue", 136, 100), ("메디대구", "", 258, 112), ("AI", "vio", 392, 100), ("병원", "green", 514, 112)]
    for n, cls, y, h in lanes:
        p.zone(48, y - 8, 1304, h + 16)
        p.text(60, y + h / 2 - 13, 84, n, "h")
    for i, s in enumerate(["① 찾기", "② 가입", "③ 묻기", "④ 예약 요청", "⑤ 병원 답", "⑥ 방문 · 사후관리"]):
        p.text(X0 + i * (W + G), 96, W, s, "h c", "color:#1f6feb")
    cells = {
        0: ["병원·가격 보기|로그인 없이", "거주국 + 3문항|체류 형태 확인, 동의", "챗봇에 질문|자기 언어로", "요청서 보내기|희망 일시 1~3개", "답 확인|제안이면 수락·취소", "방문, 채팅|만족도 남기기"],
        1: ["등록 병원만 표시|출처·확인일 붙임", "예약 자격 판단|국내 거주·한국 국적은<br>예약 안 됨", "안전 검사|응급이면 119 안내<br>개인정보 가림", "요청서 검사|자격 · 병원 · 동의<br>시간 겹침", "상태·이력 저장|바뀌면 환자에게 알림", "방문 전 알림|48 · 24 · 2시간 전<br>방문 뒤 수수료 계산"],
        2: [None, None, "찾아서 답하기|병원·가격·절차<br>요청서 초안까지", "환자 글 번역|한국어로", "답장 초안 · 번역|환자 언어로", "채팅 번역·요약|주요 키워드 정리"],
        3: [None, "입점 신청|운영팀이 승인", None, "요청함에서 확인|원문과 번역 함께", "확정 · 제안 · 거절|초안은 직원이 고쳐서<br>직접 보냄", "방문·결제 확인|사후관리 답장<br>(제공 병원만)"],
    }
    pos = {}
    for r, row in cells.items():
        _, cls, y, h = lanes[r]
        for c, v in enumerate(row):
            if v:
                t, d = v.split("|")
                p.box(X0 + c * (W + G), y, W, h, t, d, cls + " c")
                pos[r, c] = (X0 + c * (W + G), y, h)
    for c in range(6):
        x = X0 + c * (W + G) + W / 2
        rows = [r for r in range(4) if (r, c) in pos]
        for a, b in zip(rows, rows[1:]):
            if b - a > 1:
                continue
            p.arrow([(x, pos[a, c][1] + pos[a, c][2]), (x, pos[b, c][1])], "k", both=(c in (2, 4, 5)))
    for c in range(5):
        x = X0 + c * (W + G) + W
        p.arrow([(x, 186), (x + G, 186)], "b")
    # 상태
    p.text(48, 652, 700, "예약 상태는 정해진 길로만 바뀐다", "h")
    p.text(48, 680, 1304, "화살표 색은 바꾸는 쪽: <b style='color:#15803d'>병원</b> · <b style='color:#1f6feb'>환자</b> · <b style='color:#5b6a80'>시스템</b>. 그림에 없는 변경은 서버가 막고, 바뀔 때마다 이력을 남긴다", "", "font-size:15px;color:#3a4a63")
    S = lambda x, y, t, d, cls="": p.box(x, y, 150, 58, t, d, cls + " c")
    S(110, 770, "요청됨", "pending", "blue")
    S(420, 770, "시간 제안", "proposed", "green")
    S(730, 770, "확정", "confirmed", "solid")
    S(990, 770, "방문 완료", "visited", "green")
    S(1202, 770, "결제 확인", "paid", "green")
    S(990, 864, "방문 안 함", "no_show")
    p.box(110, 872, 150, 50, "거절", "", "c"); p.box(290, 872, 150, 50, "취소", "", "c"); p.box(470, 872, 150, 50, "기간 지남", "", "c")
    p.arrow([(260, 799), (420, 799)], "g", "다른 시간 제안<br>(다시 제안 가능)", (340, 776))
    p.arrow([(570, 799), (730, 799)], "b", "제안 수락", (650, 785))
    p.arrow([(185, 770), (185, 738), (805, 738), (805, 770)], "g", "바로 확정", (495, 738))
    p.arrow([(880, 799), (990, 799)], "g")
    p.arrow([(1140, 799), (1202, 799)], "g")
    p.arrow([(805, 828), (805, 893), (990, 893)], "g")
    p.arrow([(185, 828), (185, 850)], "k", head=False)
    p.arrow([(495, 828), (495, 850)], "k", head=False)
    p.arrow([(185, 850), (545, 850)], "k", head=False)
    p.arrow([(185, 850), (185, 872)], "g"); p.arrow([(365, 850), (365, 872)], "b"); p.arrow([(545, 850), (545, 872)], "k")
    p.text(1160, 862, 192, "결제 확인된 금액 ×<br>회원 등급 요율 = 수수료", "", "font-size:15px;line-height:1.45;color:#3a4a63")
    return p


# ------------------------------------------------------------------ 3. 시스템
def p3():
    p = Page(3, "시스템 구조", "웹 하나, 서버 하나, 데이터베이스 하나로 단순하게", "근거: apps/web-platform · backend/src/main.py · docs/deploy-vercel.md · vercel.json")
    p.zone(48, 112, 300, 580); p.zone(448, 112, 450, 580); p.zone(998, 112, 354, 280); p.zone(998, 412, 354, 280)
    p.text(48, 122, 300, "화면", "h c"); p.text(48, 148, 300, "React · TypeScript · Vite, Vercel 배포", "c", "font-size:14px;color:#4a5b75")
    p.box(66, 184, 264, 150, "환자 웹", "6개 언어 · 휴대폰 화면 지원<br>병원 정보는 미리 만든<br>파일에서 바로 읽음", "blue c")
    p.box(66, 354, 264, 150, "병원 대시보드", "<code>/dashboard</code> · 병원 직원만<br>홈 · 유입 · 예약 · 사후관리<br>진료·결제 확인 · 마이 병원", "green c")
    p.box(66, 524, 264, 150, "관리자 페이지", "<code>/admin</code> · 운영팀만<br>입점 승인 · 회원 등급<br>수수료 확인", "c")
    p.text(448, 122, 450, "서버", "h c"); p.text(448, 148, 450, "FastAPI · Python 3.12, Vercel 배포 (싱가포르)", "c", "font-size:14px;color:#4a5b75")
    p.box(466, 184, 414, 64, "공통 입구 <code>/api/v1</code>", "JWT 토큰으로 환자 · 직원 · 관리자를 구분", "solid c")
    p.box(466, 280, 130, 172, "환자", "가입 · 동의<br>챗봇<br>예약 요청<br>사후관리<br>만족도", "blue c")
    p.box(608, 280, 130, 172, "병원", "요청함 · 답장<br>사후관리<br>유입 분석<br>결제 확인<br>열람 기록", "green c")
    p.box(750, 280, 130, 172, "운영", "입점 승인<br>등급 변경<br>수수료 계산<br>변경 기록", "c")
    p.box(466, 484, 414, 72, "AI 패키지 <code>ai/</code>", "챗봇 · 번역 · 초안 · 요약. 모든 LLM 호출은 여기로만", "vio c")
    p.box(466, 580, 414, 94, "정기 작업", "매일 오전 10시: 환율 갱신, 오래된 대화·파일 삭제<br>1시간마다: 방문 전 알림, 실패한 번역 다시 시도", "c")
    for x in (531, 673, 815):
        p.arrow([(x, 248), (x, 280)])
    p.arrow([(531, 452), (531, 484)], "v"); p.arrow([(673, 452), (673, 484)], "v")
    p.text(998, 122, 354, "Supabase", "h c")
    p.box(1016, 158, 318, 66, "PostgreSQL", "테이블 29개", "c")
    p.box(1016, 234, 318, 66, "Realtime", "새 알림을 화면에 바로 전달", "c")
    p.box(1016, 310, 318, 66, "Storage (비공개)", "사후관리 사진·영상, 1시간짜리 주소로만 봄", "c")
    p.text(998, 422, 354, "외부 서비스", "h c")
    p.box(1016, 458, 318, 120, "LLM 3곳 (앞에서부터)", "OpenRouter: DeepSeek<br>NVIDIA: Nemotron<br>Google: Gemini", "vio c")
    p.box(1016, 590, 154, 84, "한국은행 ECOS", "환율", "c"); p.box(1180, 590, 154, 84, "웹 푸시", "브라우저 알림", "c")
    p.arrow([(348, 216), (448, 216)], "b", "요청", (398, 202)); p.arrow([(448, 429), (348, 429)], "k", "응답", (398, 415))
    p.arrow([(898, 216), (998, 216)], "k", "읽기·쓰기", (948, 202), both=True)
    p.arrow([(898, 520), (998, 520)], "v", "개인정보<br>가린 글", (948, 496))
    p.arrow([(898, 632), (998, 632)], "k")
    p.text(48, 716, 600, "이렇게 만든 이유", "h")
    p.text(48, 744, 1304, """<table><tr><th style="width:250px">선택</th><th>이유</th><th style="width:420px">대신 감수한 것</th></tr>
<tr><td>환자 웹과 대시보드를 한 앱으로</td><td>로그인·디자인·병원 정보를 함께 쓰고, 배포를 한 번만 하면 됨</td><td>권한은 화면이 아니라 서버에서 반드시 다시 확인</td></tr>
<tr><td>병원 정보는 파일로 미리 생성</td><td>자주 안 바뀌는 공공데이터라 서버를 거치지 않아도 되고 화면이 빨리 뜸</td><td>병원 정보를 고치면 다시 배포해야 반영됨</td></tr>
<tr><td>예약 상태는 한 파일에서만 변경</td><td>환자·병원·시스템이 모두 같은 규칙을 거쳐 상태를 바꿈</td><td>동시에 들어온 요청까지 막는 DB 잠금은 운영 전 검토</td></tr>
<tr><td>LLM 제공자 3곳을 순서대로</td><td>한 곳이 한도 초과나 오류면 다음 모델이 이어서 답함</td><td>제공자마다 답이 조금씩 달라 같은 평가로 확인</td></tr></table>""", "")
    return p


# ------------------------------------------------------------------ 4. AI
def p4():
    p = Page(4, "AI 설계", "숫자는 데이터에서, 위험한 것은 코드가 먼저, 결정은 사람이", "근거: ai/agent/core · ai/agent/tools · ai/llm/safety.py · docs/챗봇-DeepSeek-평가-2026-12-03.md")
    p.text(48, 100, 700, "환자 쪽: 챗봇 한 번의 답이 나오는 과정", "h")
    p.box(48, 222, 136, 130, "환자 질문", "6개 언어", "blue c")
    p.zone(222, 136, 262, 302); p.text(222, 145, 262, "① 안전 검사 (코드)", "h c")
    p.box(238, 180, 230, 72, "응급 표현", "119 안내 고정 문구로 바로 끝", "red c")
    p.box(238, 264, 230, 72, "개인정보", "이메일·전화·여권번호를 가림", "c")
    p.box(238, 348, 230, 76, "의료 판단 질문", "그 부분만 거절하라고 지시", "c")
    p.zone(530, 136, 226, 302); p.text(530, 145, 226, "② 챗봇 (LLM 1개)", "h c")
    p.box(546, 180, 194, 244, "필요한 도구를<br>스스로 고름", "한 번에 최대 5차례,<br>45초까지<br><br>결과를 보고<br>더 찾거나 답함<br><br>제출 도구는 없음", "vio c")
    p.zone(832, 136, 300, 302); p.text(832, 145, 300, "③ 도구 12개 (코드)", "h c")
    for i, (t, d) in enumerate([("병원 4", "진료과 안내 · 검색 · 조건 맞춤 제안 · 상세"), ("정보 2", "가격 · 안내 문서"), ("예약 4", "가능 시간 · 요청서 초안 · 체류 · 내 예약"), ("병원 문의 2", "질문 초안 · 사후관리 채팅 열기")]):
        p.box(848, 178 + i * 63, 268, 57, "", f"<b style='color:#172b4d'>{t}</b><br><span style='font-size:14px'>{d}</span>", "c")
    p.box(1180, 180, 172, 244, "④ 답변", "글은 LLM이<br>환자 언어로 씀<br><br>병원·가격 카드는<br><b>코드가 데이터로</b><br>만듦<br><br>예약은 환자가<br>버튼으로 제출", "blue c")
    p.arrow([(184, 287), (222, 287)], "b"); p.arrow([(484, 287), (530, 287)], "k")
    p.arrow([(756, 250), (832, 250)], "v", "호출", (794, 236)); p.arrow([(832, 330), (756, 330)], "v", "결과", (794, 346))
    p.arrow([(643, 438), (643, 464), (1266, 464), (1266, 424)], "k", "최종 답", (960, 464))

    p.text(48, 500, 700, "병원 쪽: AI는 초안까지, 보내는 것은 직원", "h")
    p.box(48, 534, 172, 92, "환자 글", "해외 번역에 동의한 글만", "blue c")
    p.box(266, 534, 220, 92, "AI", "한국어 번역 · 답장 초안<br>사후관리 대화 요약", "vio c")
    p.box(532, 534, 220, 92, "직원이 확인", "초안을 고치고 직접<br>[보내기]를 누름", "green c")
    p.box(798, 534, 172, 92, "환자에게", "환자 언어로 번역해 전달", "blue c")
    p.arrow([(220, 580), (266, 580)], "b"); p.arrow([(486, 580), (532, 580)], "v"); p.arrow([(752, 580), (798, 580)], "g")
    p.text(1010, 534, 342, "초안에 <b>금액이 들어간 문장은 코드가 뺀다</b>. 건강정보 칸은 AI에 보내지 않는다. 번역이 실패하면 원문을 그대로 보여 준다.", "", "font-size:15px;line-height:1.5;color:#3a4a63")

    p.text(48, 660, 400, "모델이 멈추면 다음 모델로", "h")
    for i, (t, d) in enumerate([("1. DeepSeek V4.1 Flash", "OpenRouter, 입력을 수집하는 서버는 제외"), ("2. Nemotron 3.5", "NVIDIA 무료 체험"), ("3. Gemini 3.5 Flash", "Google 무료 키")]):
        p.box(48, 694 + i * 76, 330, 58, t, f"<span style='font-size:14px'>{d}</span>", "vio c")
        if i:
            p.arrow([(213, 676 + i * 76), (213, 694 + i * 76)], "v")
    p.text(424, 660, 420, "AI가 하지 않는 일", "h")
    p.text(424, 692, 440, """<table><tr><td>진단·효과·부작용 판단</td><td>병원 상담으로 안내</td></tr><tr><td>병원 순위·실력 비교</td><td>언어·날짜·지역 조건만 봄</td></tr><tr><td>가격·진료시간 만들기</td><td>없으면 "정보 없음"</td></tr><tr><td>예약 제출·확정</td><td>제출은 환자, 시간은 병원</td></tr><tr><td>비자 안내</td><td>대사관·영사관으로 안내</td></tr></table>""", "")
    p.text(910, 660, 442, "평가 결과 (DeepSeek, 12/3, 가상 데이터)", "h")
    p.text(910, 692, 442, """<table><tr><td>질문에 맞는 도구 고르기</td><td><b>26 / 27</b></td></tr><tr><td>찾기부터 예약까지 시나리오</td><td><b>12 / 12</b></td></tr><tr><td>예약 빈칸을 한 번에 묻기</td><td><b>4 / 4</b></td></tr><tr><td>국내 거주자 예약 막기</td><td><b>6 / 6</b></td></tr><tr><td>시나리오 8번 대화 시간</td><td><b>35초</b> (Nemotron 48~267초)</td></tr></table>""", "")
    return p


# ------------------------------------------------------------------ 5. 데이터 · 안전장치
def p5():
    p = Page(5, "데이터와 안전장치", "병원 정보에는 출처를 남기고, 법으로 막힌 일은 코드에서 막는다", "근거: data/etl · backend/src/modules/*/models.py · docs/compliance.md (법률 자문 아님)")
    p.text(48, 100, 800, "병원 데이터가 화면까지 가는 길", "h")
    steps = [("공식 데이터", "심평원 병원·진료시간·비급여<br>진흥원 등록 병원 161곳", ""), ("검증", "영업 중인지 대조<br>등록 병원만 남김", ""), ("빈칸 채움", "API에 없는 진료시간만<br>출처·확인일 없으면 안 넣음", "amb"), ("저장", "CSV → 데이터베이스<br>CSV → 환자 웹 파일", ""), ("화면 · 챗봇", "출처·확인일 표시<br>없으면 \"정보 없음\"", "blue")]
    for i, (t, d, c) in enumerate(steps):
        x = 48 + i * 266
        p.box(x, 134, 240, 92, t, d, c + " c")
        if i:
            p.arrow([(x - 26, 180), (x, 180)])
    p.text(48, 234, 1304, "가격 가이드는 병원 이름 없이 지역 범위만 보여 준다. 피부·성형은 공공 가격이 거의 없어 시장 예상가(참고용)를 쓰고, 정식 공개 전에 다시 확인한다.", "", "font-size:15px;color:#3a4a63")

    p.text(48, 278, 900, "핵심 테이블 관계 <span style='font-size:15px;font-weight:500;color:#4a5b75'>(전체 29개 중 14개 · 1 = 하나, N = 여러 개)</span>", "h")
    p.zone(48, 310, 1304, 330)
    def T(x, y, t, d, cls=""):
        p.box(x, y, 200, 62, f"{t}", f"<code>{d}</code>", cls + " c")
    T(72, 330, "챗봇 대화", "chat_sessions", "blue"); T(72, 444, "환자", "patients", "blue"); T(72, 558, "동의", "consents", "blue")
    T(342, 330, "챗봇 메시지", "chat_messages", "blue")
    T(448, 444, "예약 요청서", "booking_requests", "solid")
    T(342, 558, "상태 이력", "booking_events"); T(574, 558, "병원 답장", "replies"); T(806, 558, "만족도 (내부용)", "satisfaction")
    T(806, 330, "사후관리 대화", "aftercare_threads", "green"); T(1096, 330, "사후관리 메시지", "aftercare_messages", "green")
    T(806, 444, "입점 병원", "tenants", "green"); T(1096, 444, "병원 공공 정보", "hospitals")
    T(1096, 558, "진료시간 · 진료과", "hospital_hours 외")
    R = lambda pts, a, b, pa, pb: (p.arrow(pts, "k", head=False, w=1.8), p.tags.append(f'<div class="abs" style="left:{pa[0]}px;top:{pa[1]}px;font-size:14px;font-weight:700">{a}</div><div class="abs" style="left:{pb[0]}px;top:{pb[1]}px;font-size:14px;font-weight:700">{b}</div>'))
    R([(172, 444), (172, 392)], "1", "N", (180, 424), (180, 394))
    R([(172, 506), (172, 558)], "1", "N", (180, 508), (180, 538))
    R([(272, 361), (342, 361)], "1", "N", (276, 341), (326, 341))
    R([(272, 475), (448, 475)], "1", "N", (276, 455), (432, 455))
    R([(806, 475), (648, 475)], "1", "N", (794, 455), (652, 455))
    R([(1006, 475), (1096, 475)], "1", "1", (1010, 455), (1084, 455))
    R([(1196, 506), (1196, 558)], "1", "N", (1204, 508), (1204, 538))
    R([(1006, 361), (1096, 361)], "1", "N", (1010, 341), (1080, 341))
    R([(600, 444), (600, 361), (806, 361)], "1", "1", (608, 424), (794, 341))
    p.arrow([(548, 506), (548, 532)], "k", head=False, w=1.8); p.arrow([(442, 558), (442, 532), (906, 532), (906, 558)], "k", head=False, w=1.8); p.arrow([(674, 532), (674, 558)], "k", head=False, w=1.8)
    for x, y, s in [(556, 508, "1"), (450, 538, "N"), (682, 538, "N"), (914, 538, "1")]:
        p.tags.append(f'<div class="abs" style="left:{x}px;top:{y}px;font-size:14px;font-weight:700">{s}</div>')

    p.text(48, 660, 900, "안전장치", "h")
    p.text(48, 690, 1304, """<table><tr><th style="width:170px">지킬 것</th><th>코드에서 하는 일</th><th style="width:300px">근거</th></tr>
<tr><td>유치 대상</td><td>국내 거주 외국인·한국 국적은 서버가 예약을 막음. 등록 병원만 목록에 나오고 요청을 받음</td><td>의료법 제27조 · 해외진출법 제6·24조</td></tr>
<tr><td>의료 판단</td><td>챗봇이 진단·효과·부작용 질문을 거절. 만족도는 병원 내부용으로만 쓰고 환자에게 공개하지 않음</td><td>의료법 제27·56조</td></tr>
<tr><td>동의</td><td>병원 전달 · 건강정보 · 해외 AI 번역을 따로 받고, 필요한 동의가 없으면 요청서를 받지 않음</td><td>개인정보 보호법 제17·23·28조의8</td></tr>
<tr><td>보관과 접근</td><td>챗봇 대화는 30일 뒤 삭제. 병원은 자기 환자만 보고, 예약·사후관리 열람 기록을 남김. 비밀번호는 해시로 저장</td><td>팀 기준 (30일의 법적 기준은 미확인)</td></tr>
<tr><td>수수료 상한</td><td>관리자 화면에서 수수료와 회원비를 더해 의원 30% · 병원 20% · 상급종합 15% 이하인지 확인</td><td>해외진출법 제9조 (회원비 합산은 미확인)</td></tr></table>""", "")
    return p


pages = [p1(), p2(), p3(), p4(), p5()]
html = (f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>메디대구 설계도</title><style>{CSS}</style></head><body>'
        + "\n".join(p.render() for p in pages) + "</body></html>")
src = OUT / "메디대구-설계도.html"
src.write_text(html, encoding="utf-8")
subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={OUT / '메디대구-설계도.pdf'}", src.as_uri()], check=True, capture_output=True)
print("ok", OUT)
