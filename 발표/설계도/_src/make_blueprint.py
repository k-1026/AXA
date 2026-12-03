"""메디대구 설계도 (A4 가로) → HTML · PDF. 시스템 아키텍처 · 화면 · DB · API · AI 설계서 + 부록.
실행: python make_blueprint.py   (Google Chrome 필요)
결과: 발표/설계도/메디대구-설계도.html · 메디대구-설계도.pdf
내용 기준: origin/main 커밋 BASE의 코드. 코드가 바뀌면 extract.py로 db.json · api.json을 다시 뽑고, desc.py 설명과 글, BASE를 같이 고친다.
화면 캡처(화면/*.jpg): 로컬 DB에 가상 환자·가상 병원 데이터만 넣고 찍음.
좌표 단위: 한 쪽 = 1400 x 990 (A4 가로 비율), 글자 14 = 인쇄 약 8.4pt
"""
import json
import pathlib
import subprocess

from desc import APIS, COMMON, TABLES

SRC = pathlib.Path(__file__).resolve().parent
OUT = SRC.parent
DB = json.loads((SRC / "db.json").read_text(encoding="utf-8"))
API = {(a["method"], a["path"]): a for a in json.loads((SRC / "api.json").read_text(encoding="utf-8")) if a["path"] != "/"}
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
BASE, DATE = "bd39405", "2026-12-03"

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
.sm { font-size: 13.5px; line-height: 1.4; color: #3a4a63 } .sm b { color: #172b4d }
.tb td, .tb th { padding: 4px 8px; font-size: 14px } .tb th { background: #f3f6fa; font-size: 13px }
.ent { border: 1.5px solid #5b6a80; border-radius: 6px; background: #fff; overflow: hidden; font-size: 12.5px; line-height: 16.5px; color: #3a4a63 }
.ent h5 { margin: 0; padding: 3px 8px; font-size: 14px; line-height: 16.5px; color: #172b4d; background: #f3f6fa; border-bottom: 1px solid #c3ccd9; white-space: nowrap } .ent h5 small { font: 11.5px Menlo, monospace; color: #4a5b75 }
.ent div { padding: 0 8px; white-space: nowrap; font-family: Menlo, "Apple SD Gothic Neo", monospace; font-size: 11.5px } .ent u { text-decoration: none; font-weight: 700; display: inline-block; width: 24px; color: #1f6feb } .ent u.f { color: #15803d }
.ent.plan { border-style: dashed } .ent.blue h5 { background: #dbe8fd } .ent.green h5 { background: #d8f0de } .ent.solid { background: #fff; color: #3a4a63; border-width: 2.5px } .ent.solid h5 { background: #1f6feb; color: #fff } .ent.solid h5 small { color: #e8f0fe }
.shot { border: 1px solid #c3ccd9; border-radius: 8px; overflow: hidden } .shot img { display: block; width: 100% }
.row { display: grid; align-items: center; height: 20px; font-size: 12.5px; border-bottom: 1px solid #e6eaf0; white-space: nowrap; column-gap: 6px; color: #3a4a63; overflow: hidden } .row code { font-size: 11.5px; color: #172b4d } .row > * { overflow: hidden }
.rh { height: 24px; display: flex; gap: 8px; align-items: center; background: #f3f6fa; border-top: 2px solid #1f6feb; padding: 0 6px; font-size: 13px; white-space: nowrap; overflow: hidden } .rh b { font-size: 14.5px }
.col { position: absolute; top: 100px } .blk { margin-bottom: 12px }
pre { margin: 0; font: 12.5px/1.45 Menlo, "Apple SD Gothic Neo", monospace; background: #f7f9fc; border: 1px solid #d7dce3; border-radius: 6px; padding: 7px 10px; color: #172b4d; white-space: pre-wrap; word-break: break-all }
.m { display: inline-block; min-width: 44px; text-align: center; border-radius: 4px; font: 700 11px/16px Menlo, monospace; color: #fff; padding: 0 4px } .GET { background: #15803d } .POST { background: #1f6feb } .PATCH, .PUT { background: #c2620c } .DELETE { background: #c81e1e }
.num { display: inline-block; width: 20px; height: 20px; border-radius: 50%; background: #c2620c; color: #fff; font-size: 13px; font-weight: 700; line-height: 20px; text-align: center }
code { font-family: Menlo, monospace; font-size: .88em }
"""
COL = {"b": "#1f6feb", "g": "#15803d", "v": "#7c3aed", "a": "#c2620c", "k": "#5b6a80", "r": "#c81e1e"}


class Page:
    def __init__(self, chap, title, lede, src):
        self.chap, self.title, self.lede, self.src = chap, title, lede, src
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

    def ent(self, x, y, w, t, rows, cls=""):
        """ERD 상자. rows = ["PK id", "FK patient_id", "status"]"""
        h = 41 + len(rows) * 16.5 + 4
        out = ""
        for r in rows:
            k, _, n = r.partition(" ") if r[:2] in ("PK", "FK") else ("", "", r)
            out += f'<div><u class="{"f" if k == "FK" else ""}">{k}</u>{n}</div>'
        self.html.append(f'<div class="abs ent {cls}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"><h5>{TABLES[t][0]}<br><small>{t}</small></h5>{out}</div>')
        return (x, y, w, h)

    def rel(self, pts, one=True, c="#5b6a80", far="N"):
        """관계선: pts[0] = 부모(1), pts[-1] = 자식(N 또는 1)"""
        d = "M" + " L".join(f"{a} {b}" for a, b in pts)
        self.svg.append(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="1.6" stroke-linejoin="round" marker-start="url(#one)" marker-end="url(#{"many" if far == "N" else "one"})"/>')

    def diamond(self, cx, cy, w, h, s):
        self.svg.append(f'<path d="M{cx} {cy - h / 2}L{cx + w / 2} {cy}L{cx} {cy + h / 2}L{cx - w / 2} {cy}z" fill="#fff8ef" stroke="#c2620c" stroke-width="1.6"/>')
        self.tags.append(f'<div class="abs" style="left:{cx}px;top:{cy}px;transform:translate(-50%,-50%);font-size:14px;line-height:1.3;font-weight:700;text-align:center;white-space:nowrap">{s}</div>')

    def render(self, no, total):
        mk = "".join(f'<marker id="m{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{v}"/></marker>' for k, v in COL.items())
        mk += ('<marker id="mk" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0L10 5L0 10z" fill="#5b6a80"/></marker>'
               '<marker id="one" viewBox="0 0 12 12" refX="12" refY="6" markerWidth="12" markerHeight="12" markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M6 1V11" stroke="#5b6a80" stroke-width="1.6"/></marker>'
               '<marker id="many" viewBox="0 0 12 12" refX="12" refY="6" markerWidth="12" markerHeight="12" markerUnits="userSpaceOnUse" orient="auto"><path d="M2 6L12 1M2 6L12 11M2 6H12" stroke="#5b6a80" stroke-width="1.6" fill="none"/></marker>')
        return (f'<section class="sheet"><div class="pg">'
                f'<div class="abs hd"><i>{self.chap}</i><b>{self.title}</b><span>{self.lede}</span></div>' + "".join(self.html)
                + f'<svg class="abs" style="left:0;top:0" width="1400" height="989" viewBox="0 0 1400 989"><defs>{mk}</defs>{"".join(self.svg)}</svg>'
                + "".join(self.tags)
                + f'<div class="abs ft"><span>메디대구 설계도 · 팀 AXA · {DATE} · 코드 기준 main {BASE}</span><span>{self.src}</span><span>{no} / {total}</span></div></div></section>')


LEGEND = ('<div class="leg"><span><i style="border-color:#1f6feb;background:#eef4fe"></i>환자 쪽</span><span><i style="border-color:#15803d;background:#edf8f0"></i>병원 쪽</span>'
          '<span><i style="border-color:#7c3aed;background:#f5f0fe"></i>AI</span><span><i style="border-color:#c3ccd9;background:#fff"></i>시스템</span><span><i style="border-color:#7a8699;border-style:dashed"></i>계획 (아직 안 만듦)</span></div>')


def T(rows, head=None, cls="", w=()):
    """표. rows = [[칸, ...]], w = 열 너비"""
    ws = lambda i: f' style="width:{w[i]}px"' if i < len(w) and w[i] else ""
    h = "<tr>" + "".join(f"<th{ws(i)}>{c}</th>" for i, c in enumerate(head)) + "</tr>" if head else ""
    return f'<table class="{cls}">' + h + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"


# ------------------------------------------------------------------ 표지 겸 전체
def cover():
    p = Page("메디대구 설계도", "전체 설계도", "대구 의료기관과 외국인 환자를 연결하는 AI 기반 의료관광 플랫폼", "근거: README.md · bm/요금안-or-검토.md")
    p.html.append('<div class="abs" style="left:48px;right:48px;top:88px;border-top:3px solid #1f6feb"></div>')
    facts = [("문제", "외국인은 대구 병원을 고를 근거가 없다", "대구 등록 병원 161곳 중 정부 사이트에 상세 정보가 있는 곳은 7곳뿐"),
             ("대상", "해외에 사는 외국인 환자, 먼저 대만", "미용·외래로 짧게 방문하는 사람. 국내 거주 외국인은 정보만 볼 수 있음"),
             ("해결", "찾기 → 묻기 → 예약 → 사후관리를 한 곳에서", "6개 언어로 안내하고, 병원 정보에는 출처와 확인일을 붙임")]
    for i, (k, t, d) in enumerate(facts):
        p.text(48 + i * 442, 102, 420, f'<div style="color:#1f6feb;font-weight:800;font-size:15px">{k}</div><div class="h">{t}</div><div style="font-size:15px;line-height:1.42;color:#3a4a63;margin-top:3px">{d}</div>', "")
    y = -14
    p.box(48, 330 + y, 190, 210, "외국인 환자", "자기 언어로 병원을 찾고 물어봄<br><br>예약 요청은 <b>환자가 직접</b> 보냄", "blue c")
    p.box(1162, 330 + y, 190, 210, "대구 입점 병원", "외국인환자 유치 등록 의료기관<br><br>예약 시간은 <b>병원이</b> 정함", "green c")
    p.zone(400, 224 + y, 600, 484)
    p.text(400, 237 + y, 600, "메디대구 플랫폼", "h c")
    p.box(420, 274 + y, 272, 130, "환자 웹", "병원 지도·정보 · 가격 가이드<br>챗봇 · 상담/예약<br>사후관리 · 마이페이지", "blue c")
    p.box(708, 274 + y, 272, 130, "병원 대시보드", "요청함·캘린더 · 유입 분석<br>사후관리 · 진료·결제 확인<br>마이 병원", "green c")
    p.box(420, 448 + y, 560, 62, "서버 (API)", "로그인 · 동의 · 예약 상태 · 알림 · 권한 확인", "c")
    p.box(420, 554 + y, 272, 134, "AI", "챗봇: 도구로 찾아서 답함<br>병원 쪽: 번역 · 답장 초안 · 대화 요약", "vio c")
    p.box(708, 554 + y, 272, 134, "데이터베이스", "병원 정보 · 계정과 동의<br>예약과 이력 · 대화", "c")
    for x in (556, 844):
        p.arrow([(x, 404 + y), (x, 448 + y)], both=True)
        p.arrow([(x, 510 + y), (x, 554 + y)], both=True)
    p.arrow([(238, 388 + y), (400, 388 + y)], "b", "질문 · 예약 요청", (319, 370 + y))
    p.arrow([(400, 480 + y), (238, 480 + y)], "b", "출처 붙은 정보<br>병원 답장 · 알림", (319, 508 + y))
    p.arrow([(1000, 388 + y), (1162, 388 + y)], "g", "예약 요청서<br>(한국어 번역)", (1081, 362 + y))
    p.arrow([(1162, 480 + y), (1000, 480 + y)], "g", "확정 · 제안 · 거절<br>답장", (1081, 508 + y))
    p.box(48, 600 + y, 290, 108, "운영팀 (관리자 페이지)", "병원 입점 승인 · 회원 등급 관리<br>수수료 계산 확인", "c")
    p.arrow([(338, 654 + y), (400, 654 + y)])
    p.box(1062, 600 + y, 290, 108, "공공데이터 + 직접 채움", "심평원 · 보건산업진흥원<br>빈칸만 직접 확인, 출처·확인일 기록", "c")
    p.arrow([(1062, 654 + y), (1000, 654 + y)])
    p.text(48, 704, 400, "차례", "h")
    p.toc = len(p.html)
    p.text(0, 0, 0, "", "")
    p.text(908, 704, 440, "지금 어디까지 만들었나", "h")
    p.text(908, 734, 444, T([["동작함", "찾기부터 사후관리까지 전체 흐름. 예약은 시연용 <b>가상 병원 4곳</b>만 받음"], ["계획", "유치사업자 등록 뒤 실제 병원 입점, 수수료 청구·결제 기능"],
                             ["수익 (가정)", "방문·결제가 확인된 진료비의 13% (기본) 또는 8% (프리미엄, 연 180만 원)"]]), "")
    p.text(48, 921, 800, LEGEND, "")
    return p


# ------------------------------------------------------------------ 1. 시스템 아키텍처
def arch():
    p = Page("1-1", "시스템 구성도", "서버 · 네트워크 · 외부 연계. 선 위 글자는 통신 방식", "근거: vercel.json · docs/deploy-vercel.md · backend/src/main.py · .github/workflows")
    # 사용자
    p.zone(48, 104, 230, 560); p.text(48, 114, 230, "사용자 브라우저", "h c")
    p.box(64, 152, 198, 110, "환자", "휴대폰·PC 웹<br>6개 언어", "blue c"); p.box(64, 282, 198, 110, "병원 직원", "병원 대시보드<br><code>/dashboard</code>", "green c"); p.box(64, 412, 198, 110, "운영팀", "관리자 페이지<br><code>/admin</code>", "c")
    p.box(64, 542, 198, 106, "브라우저 푸시", "창을 닫아도 알림<br>(환자가 켠 경우)", "c")
    # Vercel
    p.zone(404, 104, 460, 560); p.text(404, 114, 460, "Vercel (main에 합치면 자동 배포)", "h c")
    p.box(422, 152, 424, 96, "웹 서버 (정적 파일)", "axa-tqse.vercel.app · React 앱 하나<br>병원 목록 JSON은 빌드할 때 만들어 함께 배포", "blue c")
    p.box(422, 300, 424, 60, "API 서버 <code>/api/v1</code>", "axa-seven.vercel.app · FastAPI · 싱가포르 리전", "solid c")
    for i, (t, d, c) in enumerate([("환자 API", "가입 · 동의 · 챗봇<br>예약 · 사후관리", "blue"), ("병원 API", "요청함 · 답장<br>통계 · 설정", "green"), ("관리자 API", "입점 승인 · 등급<br>정산 · 기록", "")]):
        p.box(422 + i * 144, 384, 136, 92, t, d, c + " c"); p.arrow([(490 + i * 144, 360), (490 + i * 144, 384)])
    p.box(422, 506, 424, 62, "AI 패키지 <code>ai/</code>", "챗봇 · 번역 · 초안 · 요약. LLM 호출은 모두 여기로", "vio c")
    p.arrow([(490, 476), (490, 506)], "v"); p.arrow([(634, 476), (634, 506)], "v")
    p.box(422, 592, 424, 58, "Vercel Cron", "매일 오전 10시: 환율 갱신 · 오래된 대화와 파일 삭제", "c")
    # 오른쪽
    p.zone(1000, 104, 352, 250); p.text(1000, 114, 352, "Supabase", "h c")
    p.box(1016, 146, 320, 58, "PostgreSQL", "테이블 29개 · 서버만 접근 (RLS 켬)", "c"); p.box(1016, 214, 320, 58, "Realtime", "새 알림을 화면에 바로 전달", "c"); p.box(1016, 282, 320, 58, "Storage (비공개)", "사후관리 사진·영상, 파일당 50MB", "c")
    p.zone(1000, 374, 352, 290); p.text(1000, 384, 352, "외부 서비스", "h c")
    p.box(1016, 416, 320, 112, "LLM 3곳 (앞에서부터)", "OpenRouter: DeepSeek V4.1 Flash<br>NVIDIA NIM: Nemotron 3.5<br>Google: Gemini 3.5 Flash", "vio c")
    p.box(1016, 538, 155, 54, "한국은행 ECOS", "환율", "c"); p.box(1181, 538, 155, 54, "웹 푸시 서비스", "브라우저 회사", "c")
    p.box(1016, 600, 320, 52, "OpenStreetMap", "병원 지도 그림 (브라우저가 직접 받음)", "c")
    p.arrow([(278, 200), (404, 200)], "b", "HTTPS<br>화면 파일", (341, 200)); p.arrow([(278, 330), (404, 330)], "b", "HTTPS<br>JSON + 토큰", (341, 330), both=True)
    p.arrow([(846, 318), (890, 318), (890, 175), (1000, 175)], "k", "TLS · SQL", (932, 175), both=True); p.arrow([(846, 340), (1000, 340)], "k")
    p.tags.append('<div class="abs tag" style="left:932px;top:356px;color:#5b6a80">HTTPS · 서명 주소</div>')
    p.arrow([(864, 472), (1000, 472)], "v", "HTTPS<br>개인정보 가린 글", (932, 472)); p.arrow([(864, 565), (1000, 565)], "k", "HTTPS", (932, 565))
    p.arrow([(1260, 538), (1260, 532), (986, 532), (986, 684), (163, 684), (163, 664)], "k", "암호화한 웹 푸시", (640, 684), dash=True)
    p.arrow([(1000, 243), (978, 243), (978, 94), (163, 94), (163, 104)], "k", "WSS 실시간 알림", (640, 94), dash=True)
    # 아래
    p.text(48, 706, 700, "저장소와 데이터 준비", "h")
    for i, (t, d) in enumerate([("공공데이터 API", "심평원 · 행정안전부<br>국립중앙의료원"), ("수집·검증 스크립트", "Python, 개발 PC에서 실행<br>등록 병원만 남기고 빈칸 채움"), ("GitHub 저장소", "코드 + 정리한 CSV<br>main에 합치면 Vercel 배포"), ("빌드 · 적재", "환자 웹용 JSON 만들기<br>DB에 병원 정보 넣기")]):
        p.box(48 + i * 238, 738, 212, 88, t, d, "c")
        if i:
            p.arrow([(22 + i * 238 + 0, 782), (48 + i * 238, 782)])
    p.box(1016, 738, 336, 88, "GitHub Actions (1시간마다)", "API 서버를 불러 방문 전 알림을 보내고<br>실패한 번역을 다시 시도", "c")
    p.text(48, 846, 1304, T([["망 구분", "사용자 ↔ 서버는 모두 HTTPS. DB 접속 정보와 외부 서비스 키는 서버 환경변수에만 있고 브라우저로 내려가지 않음"],
                             ["파일 올리기", "브라우저가 서버에서 1회용 주소를 받아 Storage에 바로 올림. 볼 때는 1시간짜리 주소를 씀"]], w=(120,)), "")
    return p


def stack():
    p = Page("1-2", "기술 스택과 보안", "무엇으로 만들었고, 무엇을 코드로 막는가", "근거: package.json · pyproject.toml · backend/src/core · docs/compliance.md (법률 자문 아님)")
    p.text(48, 96, 700, "기술 스택", "h")
    p.text(48, 126, 700, T([
        ["화면", "React 18 · TypeScript 5 · Vite 5", "환자 웹·대시보드·관리자를 앱 하나로"],
        ["화면 도구", "React Router · i18next · Leaflet", "화면 이동 · 6개 언어 · 병원 지도"],
        ["서버", "Python 3.12 · FastAPI · Pydantic", "API, 입력값 검사, API 문서 자동 생성"],
        ["DB 접근", "SQLAlchemy 2 · Alembic · psycopg 3", "테이블을 코드로 정의, 변경 이력 관리"],
        ["데이터베이스", "Supabase PostgreSQL", "실시간 알림과 파일 저장소도 함께 씀"],
        ["로그인", "JWT (HS256) · argon2id", "토큰 발급 · 비밀번호 해시"],
        ["AI", "OpenAI 호환 API · httpx", "LLM 3곳을 같은 방식으로 호출"],
        ["알림", "Supabase Realtime · Web Push (VAPID)", "사이트 안 알림 · 브라우저 알림"],
        ["배포", "Vercel · GitHub Actions", "자동 배포 · 1시간마다 정기 작업"],
        ["검사", "pytest · 챗봇 평가 세트", "서버 규칙 · AI 답변 확인"]], ["구분", "기술", "맡은 일"], "tb", (110, 290)), "")
    p.text(784, 96, 568, "보안", "h")
    p.text(784, 126, 568, T([
        ["로그인 유지", "환자 24시간, 직원·관리자 8시간. 환자는 로그아웃하면 토큰이 바로 막힘"],
        ["권한", "환자는 자기 것, 직원은 자기 병원 것만. 남의 것은 404로 답함"],
        ["로그인 시도 제한", "15분 동안 이메일당 5번, IP당 20번 실패하면 막음"],
        ["챗봇 사용 제한", "계정당 1분 10번, 하루 150번"],
        ["열람 기록", "직원이 예약·사후관리를 보거나 답하면 기록이 남음"],
        ["개인정보", "챗봇은 이메일·전화·여권번호를 가린 뒤 LLM에 보내고 저장함"],
        ["보관", "챗봇 대화는 30일 뒤 삭제. 탈퇴하면 계정은 바로 삭제"]], ["항목", "하는 일"], "tb", (130,)), "")
    p.text(48, 480, 700, "이렇게 만든 이유", "h")
    p.text(48, 510, 1304, T([
        ["환자 웹과 대시보드를 한 앱으로", "로그인·디자인·병원 정보를 함께 쓰고, 배포를 한 번만 하면 됨", "권한은 화면이 아니라 서버에서 반드시 다시 확인"],
        ["병원 정보는 파일로 미리 생성", "자주 안 바뀌는 공공데이터라 서버를 거치지 않아도 되고 화면이 빨리 뜸", "병원 정보를 고치면 다시 배포해야 반영됨"],
        ["예약 상태는 한 파일에서만 변경", "환자·병원·시스템이 모두 같은 규칙을 거쳐 상태를 바꿈", "동시에 들어온 요청까지 막는 DB 잠금은 운영 전 검토"],
        ["LLM 제공자 3곳을 순서대로", "한 곳이 한도 초과나 서버 오류면 다음 모델이 이어서 답함", "제공자마다 답이 조금씩 달라 같은 평가로 확인"]],
        ["선택", "이유", "대신 감수한 것"], "tb", (270, 560)), "")
    p.text(48, 696, 900, "법으로 막힌 일을 코드에서 막는 곳", "h")
    p.text(48, 726, 1304, T([
        ["유치 대상", "국내 거주 외국인·한국 국적은 서버가 예약을 막음. 등록 병원만 목록에 나오고 요청을 받음", "의료법 제27조 · 해외진출법 제6·24조"],
        ["의료 판단", "챗봇이 진단·효과·부작용 질문을 거절. 만족도는 병원 내부용으로만 쓰고 공개하지 않음", "의료법 제27·56조"],
        ["동의", "병원 전달 · 건강정보 · 해외 AI 번역을 따로 받고, 필요한 동의가 없으면 요청서를 받지 않음", "개인정보 보호법 제17·23·28조의8"],
        ["수수료 상한", "관리자 화면에서 수수료와 회원비를 더해 의원 30% · 병원 20% · 상급종합 15% 이하인지 확인", "해외진출법 제9조 (회원비 합산은 미확인)"]],
        ["지킬 것", "코드에서 하는 일", "근거"], "tb", (120, 820)), "")
    return p


# ------------------------------------------------------------------ 2. 화면 설계서
def ia():
    p = Page("2-1", "메뉴 구조 (IA)", "앱 하나 안에 환자 웹 · 병원 대시보드 · 관리자 페이지", "근거: apps/web-platform/src/main.tsx · i18n/ko.json · dashboard/features/analytics")
    p.box(560, 100, 280, 46, "메디대구", "", "solid c")
    lock = " <span style='color:#c2620c;font-size:12.5px;font-weight:700'>로그인</span>"
    menus = [("홈", "/", "병원 지도<br>진료과 필터<br>병원 이름 검색", 0), ("병원 정보", "/hospitals", "목록·필터<br>└ 병원 상세<br>└ 예약하기" + lock, 0), ("가격 가이드", "/prices", "진료과별<br>시술 가격 범위<br>환율로 바꿔 보기", 0), ("챗봇", "/chatbot", "질문과 답<br>병원·가격 카드<br>지난 대화", 1),
             ("상담/예약", "/booking", "병원별 상담<br>병원 답장 보기<br>방문 전 질문", 1), ("사후관리", "/aftercare", "방문한 병원과 채팅<br>사진·영상<br>보내기", 1), ("마이페이지", "/mypage", "└ 예약 관리<br>└ 저장한 병원<br>└ 방문 기록", 1), ("가이드북", "/guide", "처음 쓰는 사람을<br>위한 이용 방법<br>8단계", 0)]
    p.zone(48, 186, 1304, 250); p.text(64, 196, 600, "환자 웹 <span style='font-size:14px;font-weight:500;color:#4a5b75'>메뉴 8개</span>", "h")
    for i, (t, u, d, l) in enumerate(menus):
        p.box(62 + i * 160, 232, 152, 138, t + (lock if l else ""), f"<code>{u}</code><br>{d}", "blue c")
    p.text(64, 384, 1270, "모든 화면 공통: 위쪽에 언어(6개)·통화 선택, 알림, 로그인 · 아래쪽에 약관과 법령 안내 · 오른쪽 아래 [AI 상담] 버튼으로 챗봇 창 열기<br><code>/login</code> 로그인·회원가입 (환자 / 병원 관계자) · <code>/legal/…</code> 약관 · 그 밖의 주소는 \"찾을 수 없음\" 화면", "", "font-size:14.5px;line-height:1.55;color:#3a4a63")
    p.zone(48, 462, 1304, 218); p.text(64, 472, 900, "병원 대시보드 <code>/dashboard</code> <span style='font-size:14px;font-weight:500;color:#4a5b75'>병원 직원 로그인 · 위쪽 탭 6개</span>", "h")
    tabs = [("홈", "오늘 할 일 4칸<br>기간 성과 그래프<br>요청 → 체결 → 방문<br>전체 이용자 중 비율"), ("유입·관심", "환자에게 보이는 페이지<br>채널별 홍보 링크<br>언어별 상담·예약<br>누른 버튼"), ("상담·예약", "예약 현황 4칸<br>예약 캘린더<br>상담 채팅<br>AI 답장 초안"), ("사후관리", "처리 현황 6칸<br>사후관리 채팅<br>AI 요약<br>반복 키워드"), ("진료·결제 확인", "결제 금액 입력<br>이번 달 수수료<br>월별 매출 추이"), ("마이 병원", "병원 정보·진료시간<br>응대 언어<br>회원 등급 요청<br>사후관리 켜기")]
    for i, (t, d) in enumerate(tabs):
        p.box(62 + i * 214, 508, 206, 156, t, d, "green c")
    p.zone(48, 706, 1304, 178); p.text(64, 716, 900, "관리자 페이지 <code>/admin</code> <span style='font-size:14px;font-weight:500;color:#4a5b75'>운영팀 계정만 · 한 화면</span>", "h")
    for i, (t, d) in enumerate([("운영 현황", "새로 가입한 환자 · 병원<br>오늘 접속자"), ("입점 신청", "등록번호 확인<br>승인 · 반려"), ("회원 등급과 수수료", "기본 · 프리미엄 관리<br>월 정산, 상한 확인"), ("변경 기록", "승인·등급 변경 이력<br>메모")]):
        p.box(62 + i * 321, 752, 313, 112, t, d, "c")
    p.arrow([(700, 146), (700, 186)]); p.arrow([(700, 166), (30, 166), (30, 571), (48, 571)]); p.arrow([(30, 571), (30, 795), (48, 795)])
    p.text(48, 902, 1304, "주황색 <b style='color:#c2620c'>로그인</b> 표시는 로그인해야 쓰는 화면. 로그인하지 않고 누르면 로그인 안내가 나오고, 로그인하면 보려던 화면으로 돌아온다.", "", "font-size:14.5px;color:#3a4a63")
    return p


def flow():
    p = Page("2-2", "화면 흐름", "환자가 병원을 찾아 예약하고 사후관리를 받기까지", "근거: apps/web-platform/src/main.tsx · booking/router_patient.py · booking/service.py")
    p.zone(48, 100, 1304, 566); p.text(62, 110, 200, "환자 웹", "h")
    B = lambda x, y, t, d="", c="blue", w=164, h=72: p.box(x, y, w, h, t, d, c + " c")
    B(70, 248, "홈", "지도 · 검색")
    B(286, 148, "병원 정보", "목록 · 필터"); B(286, 248, "가격 가이드", "시술 가격 범위"); B(286, 348, "챗봇", "조건에 맞는 병원")
    B(502, 198, "병원 상세", "진료시간 · 언어 · 출처")
    for y, o in ((184, 0), (284, 0), (384, 0)):
        p.arrow([(234, 284), (260, 284), (260, y), (286, y)], "b")
    p.arrow([(450, 184), (476, 184), (476, 220), (502, 220)], "b"); p.arrow([(450, 284), (476, 284), (476, 246), (502, 246)], "b")
    p.diamond(766, 234, 132, 80, "로그인<br>했나?"); p.arrow([(666, 234), (700, 234)], "b", "")
    B(684, 108, "로그인 · 회원가입", "거주국 + 3문항, 동의", h=54); p.arrow([(766, 194), (766, 162)], "a"); p.tags.append('<div class="abs tag" style="left:798px;top:178px;color:#c2620c;background:none">아니요</div>')
    p.diamond(950, 234, 136, 80, "예약할 수<br>있나?"); p.arrow([(832, 234), (882, 234)], "g", "예", (856, 222)); p.arrow([(848, 135), (950, 135), (950, 194)], "b")
    B(1080, 108, "정보만 보기", "국내 거주 · 한국 국적", "red", 180, 54); p.arrow([(984, 214), (984, 135), (1080, 135)], "r", "아니요", (1030, 135))
    B(1120, 198, "예약하기", "날짜 · 시간 · 동의", w=200); p.arrow([(1018, 234), (1120, 234)], "g", "예", (1066, 222))
    p.arrow([(368, 420), (368, 446), (1220, 446), (1220, 270)], "v", "챗봇이 아는 칸을 미리 채워 예약 화면을 열어 줌 · 빈칸과 동의, 보내기는 환자가 직접", (794, 446), dash=True)
    p.arrow([(1320, 234), (1338, 234), (1338, 546), (1320, 546)], "b", "")
    B(1120, 510, "예약 관리", "요청됨 · 병원 답 기다림", w=200); p.tags.append('<div class="abs tag" style="left:1312px;top:380px;color:#1f6feb">요청 보냄</div>')
    p.diamond(1010, 546, 130, 92, "병원 답은?"); p.arrow([(1120, 546), (1075, 546)], "b")
    B(770, 480, "확정", "달력·알림에 표시", "solid", 150, 58); B(770, 572, "다른 시간 제안", "수락 또는 취소", "green", 150, 76)
    p.arrow([(945, 546), (934, 546), (934, 509), (920, 509)], "g"); p.arrow([(934, 546), (934, 610), (920, 610)], "g"); p.arrow([(845, 572), (845, 538)], "b", "수락", (868, 555))
    p.arrow([(1010, 592), (1010, 626), (1100, 626)], "r", "거절", (1010, 610)); B(1100, 600, "병원 다시 찾기", "병원 정보로", "red", 160, 54)
    B(530, 473, "방문", "48·24·2시간 전 알림", w=180); p.arrow([(770, 509), (710, 509)], "b")
    B(316, 473, "사후관리", "병원과 채팅 · 사진", w=164); B(316, 572, "만족도 남기기", "별점 · 이유 고르기"); p.arrow([(530, 509), (480, 509)], "b"); p.arrow([(506, 509), (506, 608), (480, 608)], "b")
    B(84, 473, "다시 예약", "마이페이지 · 방문 기록", w=164); p.arrow([(316, 509), (248, 509)], "b")
    p.zone(48, 690, 1304, 130); p.text(62, 700, 200, "병원 대시보드", "h")
    X = [1140, 924, 686, 448, 210]
    for x, (t, d) in zip(X, [("상담·예약: 새 요청", "원문과 번역을 함께 확인"), ("확정 · 제안 · 거절", "상담 답장 (AI 초안)"), ("방문 확인", "방문 완료 · 방문 안 함"), ("결제 금액 입력", "수수료 자동 계산"), ("사후관리 답장", "AI 요약 · 환자 언어 번역")]):
        B(x, 730, t, d, "green", 196 if x != 210 else 196)
    for a, b in zip(X, X[1:]):
        p.arrow([(a, 766), (b + 196, 766)], "g")
    p.arrow([(1302, 582), (1302, 730)], "b", "새 요청 알림", (1290, 676)); p.arrow([(1022, 730), (1022, 678), (968, 678), (968, 566)], "g", "답 · 알림", (968, 650))
    p.arrow([(398, 545), (398, 558), (300, 558), (300, 730)], "k", "메시지", (300, 676), both=True); p.arrow([(634, 545), (634, 640), (760, 640), (760, 730)], "k", "방문", (760, 690))
    p.text(48, 838, 1304, T([["예약할 수 있나?", "가입할 때 답한 체류 형태로 서버가 판단. 국내 거주 외국인과 한국 국적은 병원 정보만 볼 수 있음"], ["막힐 때", "동의나 빈칸이 있으면 [예약 신청하기]가 켜지지 않음 · 다른 예약과 60분 이내로 겹치면 서버가 거절하고 이유를 보여 줌"]], w=(130,)), "")
    return p


def shots(chap, title, lede, src, items):
    p = Page(chap, title, lede, src)
    for i, (img, t, u, ui, act, api) in enumerate(items):
        x, y = 48 + i % 3 * 442, 98 + i // 3 * 420
        p.text(x, y, 420, f"{i + 1}. {t} <code style='font-weight:500;font-size:13px;color:#4a5b75'>{u}</code>", "h", "font-size:17px")
        p.html.append(f'<div class="abs shot" style="left:{x}px;top:{y + 28}px;width:420px;height:262px"><img src="_src/화면/{img}.jpg"></div>')
        p.text(x, y + 297, 420, f"<b>화면</b> {ui}<br><b>동작</b> {act}<br><b>API</b> <code>{api}</code>", "sm")
    return p


def ui_patient():
    return shots("2-3", "환자 화면", "화면마다 무엇이 보이고, 누르면 무슨 일이 일어나나", "실제 앱 화면 (한국어). 환자·예약은 가상 데이터", [
        ("홈", "홈", "/", "병원 지도, 진료과 색 구분, 이름 검색, 사후관리 필터", "점을 누르면 병원 요약이 뜨고 상세로 이동. 진료과를 고르면 지도가 바로 걸러짐", "빌드된 병원 JSON (서버 호출 없음)"),
        ("병원상세", "병원 상세", "/hospitals/:id", "사진, 진료과, 요일별 진료시간, 응대 언어, 출처", "[예약하기]는 예약 화면, [병원에 상담하기]는 상담 화면으로. 자료가 없으면 빈칸이나 \"정보 없음\"", "POST /hospitals/page-views"),
        ("챗봇", "챗봇", "/chatbot", "지난 대화, 답 글, 병원·가격 카드, AI 생성 표시", "답이 쓰이는 대로 보임. 카드를 누르면 병원 상세나 예약 화면으로 이동. 응급 표현은 119 안내", "POST /chatbot/ask/stream"),
        ("예약하기", "예약하기", "/reserve/:id", "달력, 시간, 진료과·언어·국적, 요청 사항, 동의", "날짜 → 시간 → 빈칸 → 동의 순서. 다 채워야 [예약 신청하기]가 켜짐. 시간 확정은 병원이 함", "POST /hospitals/{id}/booking-requests"),
        ("예약관리", "예약 관리", "/mypage/bookings", "상태별 탭, 병원, 날짜, 예약번호, 상태 표시", "병원이 다른 시간을 제안하면 수락하거나 취소. 방문 뒤에는 [사후 관리]가 생김", "GET /me/booking-requests"),
        ("사후관리", "사후관리", "/aftercare", "방문한 병원 목록, 채팅, 사진·영상 (최대 4개)", "쓴 글은 병원에 한국어로 번역돼 보이고, 답장은 환자 언어로 옴. 급한 증상은 전화·119 안내", "POST /me/booking-requests/{id}/aftercare/messages")])


def ui_hospital():
    return shots("2-4", "병원 · 관리자 화면", "병원 직원은 오늘 할 일부터, 운영팀은 승인과 정산을", "실제 앱 화면. 병원·환자·금액은 모두 가상 데이터", [
        ("병원-홈", "대시보드 홈", "/dashboard", "오늘 할 일 4칸, 기간 성과, 요청 → 체결 → 방문", "칸을 누르면 해당 탭으로 이동. 기간을 바꾸면 직전 같은 기간과 비교", "GET /tenant/analytics/summary · series"),
        ("병원-상담예약", "상담·예약", "탭 3", "대기·제안·확정 수, 예약 캘린더, 상담 채팅", "날짜를 누르면 확정·제안·거절 처리와 수기 예약 추가. 답장은 AI 초안을 고쳐서 직접 보냄", "POST /tenant/booking-requests/{id}/{action}"),
        ("병원-사후관리", "사후관리", "탭 4", "처리 현황, 환자 채팅, 반복 키워드, 기다린 시간 색", "대화를 열면 열람 기록이 남음. [AI 요약]으로 긴 대화를 한 줄로 정리", "GET · POST /tenant/aftercare/{id}/…"),
        ("병원-결제확인", "진료·결제 확인", "탭 5", "결제 확인 진료비, 수수료, 입력 대기, 월별 매출", "방문 완료 건에 금액과 결제 수단을 넣으면 등급 요율로 수수료를 계산", "POST …/{id}/paid"),
        ("병원-마이병원", "마이 병원", "탭 6", "연락처, 응대·통역 언어, 진료시간, 회원 등급", "언어를 저장하면 환자 화면에 나옴. 연락처·진료시간 수정은 아직 그 브라우저에만 저장됨", "PATCH /tenant/me"),
        ("관리자", "관리자", "/admin", "새 회원·접속자, 입점 신청, 병원별 수수료와 상한", "[관리]에서 등급·기간·정지를 바꾸면 변경 기록이 남음. 수수료와 회원비를 더해 상한을 넘는지 보여 줌", "GET · PATCH /admin/tenants")])


# ------------------------------------------------------------------ 3. DB 설계서
def erd():
    n, m = len(DB), sum(len(t["cols"]) for t in DB.values())
    p = Page("3-1", "ERD", f"테이블 {n}개. 상자에는 중요한 컬럼만 적음 (전체 {m}개 컬럼은 3-3과 부록 A)", "근거: backend/src/modules/*/models.py (Alembic 0022까지)")
    W, GX = 184, 40
    X = [48 + i * (W + GX) for i in range(6)]
    Y = [94, 240, 402, 600, 762]
    E = {}
    def e(r, c, t, rows, cls=""):
        E[t] = p.ent(X[c], Y[r], W, t, rows, cls)
    e(0, 0, "auth_sessions", ["PK id", "FK patient_id", "expires_at", "revoked_at"], "blue")
    e(1, 0, "chat_sessions", ["PK id", "FK patient_id", "lang", "title", "state"], "blue")
    e(2, 0, "chat_messages", ["PK id", "FK session_id", "role", "content"], "blue")
    e(3, 0, "push_subscriptions", ["PK id", "FK patient_id", "endpoint"], "blue")
    e(1, 1, "consents", ["PK id", "FK patient_id", "FK booking_request_id", "kind · version", "agreed_at"], "blue")
    e(2, 1, "patients", ["PK id", "email (유일)", "password_hash", "preferred_lang", "residency", "residence_country"], "solid")
    e(3, 1, "notifications", ["PK id", "FK patient_id", "FK request_id", "kind · status"], "blue")
    e(4, 1, "satisfaction", ["PK id", "FK request_id (유일)", "score 1~5", "tags"], "blue")
    e(0, 2, "booking_questions", ["PK id", "FK request_id", "text_original", "text_translated"], "blue")
    e(1, 2, "booking_events", ["PK id", "FK request_id", "from → to_status", "actor_type", "reason"], "")
    e(2, 2, "booking_requests", ["PK id", "FK patient_id", "FK tenant_id", "FK hospital_id", "status (9가지)", "희망 · 확정 시간", "paid_amount"], "solid")
    e(3, 2, "replies", ["PK id", "FK request_id", "FK approved_by", "text_ko · translated", "ai_draft · sent_at"], "green")
    e(4, 2, "aftercare_threads", ["PK id", "FK request_id (유일)", "FK tenant_id", "status · tags", "summary"], "green")
    e(0, 3, "page_events", ["PK id", "FK hospital_id", "type · target", "visitor_key · day"], "")
    e(1, 3, "hospitals", ["PK id", "ykiho (유일)", "name_ko · name_en", "status_verdict", "source · fetched_at"], "solid")
    e(2, 3, "tenants", ["PK id", "FK hospital_id (유일)", "registration_no", "status", "plan", "aftercare_enabled"], "solid")
    e(3, 3, "staff_notifications", ["PK id", "FK tenant_id", "FK request_id", "kind · status"], "green")
    e(4, 3, "aftercare_messages", ["PK id", "FK thread_id", "FK staff_id", "sender · text", "attachments"], "green")
    e(0, 4, "hospital_hours", ["PK hospital_id (FK)", "PK day", "open · close_time", "source · checked_at"], "")
    e(1, 4, "hospital_departments", ["PK hospital_id (FK)", "PK dept_code (FK)"], "")
    e(2, 4, "staff_users", ["PK id", "FK tenant_id", "email (유일)", "role"], "green")
    e(3, 4, "manual_bookings", ["PK id", "FK tenant_id", "slot · status"], "green")
    e(4, 4, "promo_links", ["PK id", "FK tenant_id", "code (유일)"], "green")
    e(1, 5, "departments", ["PK code", "hira_code"], "")
    e(2, 5, "admin_logs", ["PK id", "FK tenant_id", "action · detail"], "")
    e(3, 5, "audit_logs", ["PK id", "FK tenant_id", "actor · action · ref"], "green")
    e(0, 5, "exchange_rates", ["PK currency", "rate", "applied_on"], "plan")
    e(4, 0, "site_visits", ["PK id", "visitor_key · day"], "plan")
    e(4, 5, "translation_attempts", ["PK id", "source · row_id", "attempts"], "plan")
    L = lambda t, f=.5: (E[t][0], round(E[t][1] + E[t][3] * f)); R = lambda t, f=.5: (E[t][0] + W, round(E[t][1] + E[t][3] * f))
    U = lambda t, d=0: (E[t][0] + W / 2 + d, E[t][1]); D = lambda t, d=0: (E[t][0] + W / 2 + d, E[t][1] + E[t][3])
    g = lambda i, lane=.5: X[i] + W + GX * lane  # i열과 i+1열 사이 세로 길
    H = lambda a, x, b: [a, (x, a[1]), (x, b[1]), b]
    p.rel([D("chat_sessions"), U("chat_messages")])
    for t in ("auth_sessions", "chat_sessions", "push_subscriptions"):
        p.rel(H(L("patients"), g(0), R(t)))
    p.rel([U("patients"), D("consents")]); p.rel([D("patients"), U("notifications")])
    y = R("patients")[1]; p.rel([R("patients"), (X[2], y)])
    p.rel(H(L("booking_requests", .2), g(1), R("consents", .4))); p.rel(H(L("booking_requests", .72), g(1, .32), R("notifications"))); p.rel(H(L("booking_requests", .88), g(1, .68), R("satisfaction")), far="1")
    p.rel([U("booking_requests"), D("booking_events")]); p.rel([D("booking_requests"), U("replies")])
    p.rel(H(R("booking_requests", .26), g(2, .3), R("booking_questions")))
    p.rel(H(L("hospitals", .5), g(2, .68), R("booking_requests", .13)))
    y = L("tenants", .5)[1]; p.rel([(X[3], y), (X[2] + W, y)])
    p.rel(H(R("booking_requests", .8), g(2, .3), R("aftercare_threads", .2)), far="1"); a = L("staff_notifications"); p.svg.append(f'<path d="M{g(2, .3)} {a[1]} L{a[0]} {a[1]}" fill="none" stroke="#5b6a80" stroke-width="1.6" marker-end="url(#many)"/>')
    p.rel(H(L("tenants", .85), g(2, .68), R("aftercare_threads", .45)))
    y = R("aftercare_threads", .75)[1]; p.rel([R("aftercare_threads", .75), (X[3], y)])
    p.rel([D("hospitals"), U("tenants")], far="1"); p.rel([U("hospitals"), D("page_events")]); p.rel([D("tenants"), U("staff_notifications")])
    y = L("hospital_departments")[1]; p.rel([(X[3] + W, y), (X[4], y)]); p.rel(H(R("hospitals", .25), g(3), L("hospital_hours")))
    p.rel([(X[5], E["departments"][1] + 38), (X[4] + W, E["departments"][1] + 38)])
    y = L("staff_users", .4)[1]; p.rel([(X[3] + W, y), (X[4], y)])
    a = R("tenants", .62); lane = g(3, .68); p.rel(H(a, lane, L("manual_bookings"))); p.rel(H(a, lane, L("promo_links")))
    yy = Y[3] - 18; p.rel([a, (lane, a[1]), (lane, yy), (g(4), yy), (g(4), L("admin_logs")[1]), L("admin_logs")]); p.rel([a, (lane, a[1]), (lane, yy), (g(4), yy), (g(4), L("audit_logs")[1]), L("audit_logs")])
    b = L("staff_users", .85); p.rel([b, (g(3, .3), b[1]), (g(3, .3), R("aftercare_messages")[1]), R("aftercare_messages")])
    ym = Y[4] - 16; p.rel([b, (g(3, .3), b[1]), (g(3, .3), ym), (X[2] + W / 2, ym), D("replies")])
    p.text(X[1], 94, W, "<b>읽는 법</b><br>선 끝 막대 = 1, 갈라진 끝 = N<br>PK 기본 키 · FK 다른 표를 가리킴<br>파란 제목 = 중심 테이블<br>하늘 = 환자, 초록 = 병원<br>점선 상자 = 연결 없는 테이블", "sm")
    p.text(48, 900, 1304, "환자가 탈퇴하면 로그인·챗봇·알림은 함께 지우고, 예약 요청서와 동의 기록은 환자 연결만 끊어 남긴다. 사후관리 사진·영상 파일은 DB가 아니라 비공개 저장소에 두고, DB에는 경로만 적는다.", "", "font-size:14px;color:#3a4a63;line-height:1.45")
    return p


def supa():
    """Supabase Schema Visualizer에서 내보낸 SVG(supabase.json으로 추린 것)를 같은 카드 모양으로, 한 쪽에 들어오게 자리만 바꿔 그림"""
    tb = {t["name"]: t["cols"] for t in json.loads((SRC / "supabase.json").read_text(encoding="utf-8"))}
    n, k = len(tb) - 1, sum(len(v) for t, v in tb.items() if t in DB)
    p = Page("3-2", "실제 DB 스키마 (Supabase)", f"운영 DB에서 내보낸 그림을 한 쪽에 맞게 배치. 내보낸 범위의 테이블 {n}개", "근거: Supabase Schema Visualizer (2026-12-03 내보냄) · backend 모델과 대조")
    W, RH, HH = 178, 17.4, 21
    X = [48 + i * 225 for i in range(6)]
    cols = [["aftercare_messages", "translation_attempts", "site_visits", "exchange_rates", "alembic_version"], ["aftercare_threads", "replies", "booking_questions"], ["booking_events", "notifications", "staff_notifications"],
            ["booking_requests", "staff_users"], ["tenants", "audit_logs"], ["hospitals", "hospital_hours"]]
    pos = {}
    key = '<svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="#1f6feb" stroke-width="2.4"><path d="m2 21 9.6-9.6M5 18l3 3"/><circle cx="15.5" cy="7.5" r="5.5"/></svg>'
    dia = lambda f: f'<svg width="9" height="9" viewBox="0 0 24 24" fill="{"#3a4a63" if f else "none"}" stroke="#3a4a63" stroke-width="2"><path d="M12 2L22 12L12 22L2 12z"/></svg>'
    for i, c in enumerate(cols):
        y = 132
        for t in c:
            h = HH + RH * len(tb[t])
            rows = "".join(f'<div style="display:grid;grid-template-columns:11px 10px 1fr auto;column-gap:3px;align-items:center;height:{RH}px;border-top:1px solid #e6eaf0;padding:0 6px"><span style="line-height:0">{key if a["pk"] else ""}</span><span style="line-height:0">{dia(a["req"])}</span><span style="font-weight:600;color:#172b4d">{a["name"]}</span><span style="font:9.2px Menlo;color:#5b6a80">{a["type"]}</span></div>' for a in tb[t])
            p.html.append(f'<div class="abs" style="left:{X[i]}px;top:{y}px;width:{W}px;border:1.2px solid #9aa7b8;border-radius:5px;background:#fff;font-size:11.5px;line-height:{RH}px;overflow:hidden;white-space:nowrap"><div style="height:{HH}px;line-height:{HH}px;background:#eef2f7;padding:0 7px;font-weight:700;font-size:12.5px">{t}</div>{rows}</div>')
            for j, a in enumerate(tb[t]):
                pos[t, a["name"]] = (i, y + HH + RH * (j + .5) + 1)
            y += h + 22
    G = lambda i, f: X[i] + W + 47 * f
    def line(src, dst, lane, top=None, lane0=None):
        (i, y), (j, z) = pos[src], pos[dst]
        a, b = (X[i] + W, y), (X[j], z)
        pts = [a, (lane0, y), (lane0, top), (lane, top), (lane, z), b] if top else [a, (lane, y), (lane, z), b]
        p.svg.append(f'<path d="M{" L".join(f"{u:.1f} {v:.1f}" for u, v in pts)}" fill="none" stroke="#5b6a80" stroke-width="1.4" stroke-linejoin="round" marker-end="url(#mk)"/>')
    B = ("booking_requests", "id"); V = ("tenants", "id"); H = ("hospitals", "id"); U = ("staff_users", "id")
    line(("aftercare_messages", "thread_id"), ("aftercare_threads", "id"), G(0, .7))
    for t in ("aftercare_threads", "replies", "booking_questions"):
        line((t, "request_id"), B, G(2, .75), 122, G(1, .72))
    for t in ("booking_events", "notifications", "staff_notifications"):
        line((t, "request_id"), B, G(2, .75))
    line(("aftercare_threads", "tenant_id"), V, G(3, .75), 112, G(1, .42)); line(("staff_notifications", "tenant_id"), V, G(3, .75), 112, G(2, .45))
    line(("booking_requests", "tenant_id"), V, G(3, .75)); line(("staff_users", "tenant_id"), V, G(3, .75))
    line(("booking_requests", "hospital_id"), H, G(4, .75), 102, G(3, .4)); line(("tenants", "hospital_id"), H, G(4, .75))
    bot = 800
    line(("aftercare_messages", "staff_id"), U, G(2, .2), bot, G(0, .35)); line(("replies", "approved_by"), U, G(2, .2), bot, G(1, .2))
    for t, c, d, i in (("audit_logs", "tenant_id", V, 4), ("hospital_hours", "hospital_id", H, 5)):  # 같은 열: 오른쪽으로 돌아감
        x, y, z = X[i] + W, pos[t, c][1], pos[d][1]
        p.svg.append(f'<path d="M{x} {y} L{x + 10} {y} L{x + 10} {z} L{x} {z}" fill="none" stroke="#5b6a80" stroke-width="1.4" marker-end="url(#mk)"/>')
    p.text(48, 822, 640, T([["코드와 대조", f"이 그림의 {n}개 테이블, 컬럼 {k}개의 이름·자료형·필수 여부·기본 키가 백엔드 모델과 <b>모두 같음</b>"], ["빠진 테이블", "내보낼 때 화면 밖에 있던 13개(환자, 챗봇, 동의 등)는 3-1 ERD와 부록 A에 있음"]], cls="tb", w=(100,)), "")
    p.text(712, 822, 640, T([["기호", f"{key} 기본 키 &nbsp; {dia(1)} 꼭 있어야 함 &nbsp; {dia(0)} 비어도 됨 &nbsp; 화살표는 가리키는 테이블 쪽"], ["alembic_version", "DB 변경 이력 도구가 만드는 표. 서비스 데이터가 아니라서 29개에 넣지 않음"]], cls="tb", w=(120,)), "")
    return p


def col_key(t, c):
    u = [c["name"]] in DB[t]["unique"]
    return " ".join(x for x in ("PK" if c["pk"] else "", "FK" if c["fk"] else "", "유일" if u and not c["pk"] else "") if x)


def typ(c):
    return c["type"].replace("TIMESTAMP WITH TIME ZONE", "timestamptz").replace("DOUBLE PRECISION", "double").replace("TIME WITHOUT TIME ZONE", "time").lower()


def desc(t, c):
    d = TABLES[t][2].get(c["name"]) or COMMON[c["name"]]
    return d + (f" → {c['fk'][0].split('.')[0]}" if c["fk"] else "")


def table_block(t, w, cols="186px 104px 48px 30px 1fr"):
    name, note, _ = TABLES[t]
    h = f'<div class="rh"><b>{name}</b><code>{t}</code><span>{note}</span></div>'
    return h + "".join(f'<div class="row" style="grid-template-columns:{cols}"><code>{c["name"]}</code><code style="color:#5b6a80">{typ(c)}</code><b style="color:#1f6feb;font-size:11.5px">{col_key(t, c)}</b><span>{"" if c["null"] else "필수"}</span><span>{desc(t, c)}</span></div>' for c in DB[t]["cols"])


def db_core():
    p = Page("3-3", "핵심 테이블 정의서", "예약 요청서와 예약 상태. 나머지 테이블은 부록 A", "근거: booking/models.py · booking/service.py TRANSITIONS")
    p.html.append(f'<div class="col" style="left:48px;width:640px">{table_block("booking_requests", 640)}</div>')
    p.html.append(f'<div class="col" style="left:712px;width:640px"><div class="blk">{table_block("booking_events", 640)}</div>{table_block("consents", 640)}</div>')
    p.text(48, 612, 700, "예약 상태는 정해진 길로만 바뀐다", "h")
    p.text(48, 640, 1304, "화살표 색은 바꾸는 쪽: <b style='color:#15803d'>병원</b> · <b style='color:#1f6feb'>환자</b> · <b style='color:#5b6a80'>시스템</b>. 그림에 없는 변경은 서버가 막고(409), 바뀔 때마다 booking_events에 1행을 남긴다", "", "font-size:15px;color:#3a4a63")
    q = Page("", "", "", "")
    S = lambda x, y, t, d, cls="": q.box(x, y, 150, 58, t, d, cls + " c")
    S(110, 770, "요청됨", "pending", "blue")
    S(420, 770, "시간 제안", "proposed", "green")
    S(730, 770, "확정", "confirmed", "solid")
    S(990, 770, "방문 완료", "visited", "green")
    S(1202, 770, "결제 확인", "paid", "green")
    S(990, 864, "방문 안 함", "no_show")
    q.box(110, 872, 150, 50, "거절", "", "c"); q.box(290, 872, 150, 50, "취소", "", "c"); q.box(470, 872, 150, 50, "기간 지남", "", "c")
    q.arrow([(260, 799), (420, 799)], "g", "다른 시간 제안<br>(다시 제안 가능)", (340, 776))
    q.arrow([(570, 799), (730, 799)], "b", "제안 수락", (650, 785))
    q.arrow([(185, 770), (185, 738), (805, 738), (805, 770)], "g", "바로 확정", (495, 738))
    q.arrow([(880, 799), (990, 799)], "g")
    q.arrow([(1140, 799), (1202, 799)], "g")
    q.arrow([(805, 828), (805, 893), (990, 893)], "g")
    q.arrow([(185, 828), (185, 850)], "k", head=False)
    q.arrow([(495, 828), (495, 850)], "k", head=False)
    q.arrow([(185, 850), (545, 850)], "k", head=False)
    q.arrow([(185, 850), (185, 872)], "g"); q.arrow([(365, 850), (365, 872)], "b"); q.arrow([(545, 850), (545, 872)], "k")
    q_html = "".join(q.html); dy = -48
    p.html.append(f'<div class="abs" style="left:0;top:{dy}px">{q_html}</div>')
    p.svg.append(f'<g transform="translate(0 {dy})">{"".join(q.svg)}</g>')
    p.tags.append(f'<div class="abs" style="left:0;top:{dy}px">{"".join(q.tags)}</div>')
    p.text(1160, 816, 192, "결제 확인된 금액 ×<br>회원 등급 요율 = 수수료", "", "font-size:15px;line-height:1.45;color:#3a4a63")
    return p


# ------------------------------------------------------------------ 4. 인터페이스(API) 설계서
def api_list():
    p = Page("4-1", "연계 목록", f"내부 API {len(API)}개와 외부 서비스. 전체 API 목록은 부록 B", "근거: backend/src/main.py · modules/*/router*.py · ai/llm/config.py · data/etl")
    p.text(48, 96, 600, "내부 연계: 화면 → 서버", "h")
    who = lambda rows: " · ".join(sorted({API[(m, u)]["auth"] for m, u, _, _ in rows} - {"-"}, key=["환자", "직원", "관리자", "내부 키"].index) + (["로그인 없이"] if any(API[(m, u)]["auth"] == "-" for m, u, _, _ in rows) else []))
    use = {"인증": "가입, 로그인, 로그아웃", "내 정보": "내 정보, 체류 형태, 탈퇴", "병원 정보·환율": "병원 목록·상세, 언어, 환율, 방문 기록", "챗봇": "질문과 답, 지난 대화", "예약 (환자)": "요청, 수락, 취소, 질문, 만족도", "사후관리 (환자)": "채팅, 사진·영상 올리기", "알림": "알림 목록, 실시간, 웹 푸시",
           "예약 (병원)": "요청 처리, 답장, AI 초안, 수기 예약", "사후관리 (병원)": "채팅, 처리 상태, AI 요약", "병원 통계": "기간 성과, 유입, 매출", "병원 설정·기록": "계정, 등급, 홍보 링크, 열람 기록", "관리자": "입점 승인, 등급, 정산, 기록", "시스템": "상태 확인, 정기 작업"}
    p.text(48, 126, 600, T([[g, str(len(r)), who(r), use[g]] for g, _, r in APIS] + [["합계", str(len(API)), "", ""]], ["묶음", "개수", "누가 부르나", "하는 일"], "tb", (130, 40, 160)), "")
    p.text(676, 96, 676, "외부 연계: 서버·브라우저 → 외부 서비스", "h")
    p.text(676, 126, 676, T([
        ["OpenRouter", "서버 → HTTPS", "가린 질문, 도구 목록 → 답 글, 부를 도구", "다음 모델로"],
        ["NVIDIA NIM", "서버 → HTTPS", "위와 같음 (2순위)", "다음 모델로"],
        ["Google Gemini", "서버 → HTTPS", "위와 같음 (3순위)", "503, 잠시 뒤 다시"],
        ["한국은행 ECOS", "서버 → HTTPS", "통계 코드, 날짜 → 통화별 환율", "저장된 값을 씀"],
        ["Supabase Storage", "둘 다 → HTTPS", "파일 이름, 크기 → 올릴 주소, 볼 주소", "글만 보낼 수 있음"],
        ["Supabase Realtime", "브라우저 ↔ WSS", "1시간 토큰 → 새 알림의 종류와 상태", "주기적으로 다시 확인"],
        ["웹 푸시 서비스", "서버 → HTTPS", "암호화한 알림 → 성공 여부", "끝난 구독은 지움"],
        ["OpenStreetMap", "브라우저 → HTTPS", "지도 좌표 → 지도 그림", "지도 배경만 비어 보임"],
        ["Vercel Cron", "Vercel → 서버", "매일 1번 환율·정리 API 호출", "다음 날 다시"],
        ["GitHub Actions", "GitHub → 서버", "1시간마다 알림·번역 API 호출", "다음 시간에 다시"]], ["상대", "방향", "보내는 것 → 받는 것", "실패하면"], "tb", (132, 148)), "")
    p.text(676, 498, 676, "데이터 수집용 공공 API <span style='font-size:14px;font-weight:500;color:#4a5b75'>(개발 PC에서 실행, 서비스 중에는 부르지 않음)</span>", "h", "font-size:17px")
    p.text(676, 528, 676, T([
        ["심평원 병원정보", "getHospBasisList", "이름, 주소, 좌표, 종별"], ["심평원 상세정보", "getDtlInfo2.8", "요일별 진료시간, 주차"],
        ["국립중앙의료원 병·의원", "getHsptlMdcncListInfoInqire", "진료시간 비교용"], ["행정안전부 인허가", "1741000/…/info", "영업 중인지 확인"]], ["상대", "기능", "받는 것"], "tb", (180, 240)), "")
    p.text(48, 620, 600, "모든 내부 API의 공통 규칙", "h")
    p.text(48, 650, 600, T([["주소", "<code>https://axa-seven.vercel.app/api/v1</code> + 경로"], ["형식", "JSON (UTF-8). 시간은 UTC, 화면에서 한국 시간으로 바꿈"], ["인증", "<code>Authorization: Bearer &lt;토큰&gt;</code>. 토큰에 환자·직원·관리자 역할이 있음"],
                             ["성공", "200 조회·변경 · 201 새로 만듦 · 204 돌려줄 내용 없음"], ["실패", "<code>{code, message, detail}</code> 한 가지 형식. 화면은 code로 문구를 고름"], ["문서", "서버 주소의 <code>/docs</code>에서 자동 생성된 명세(OpenAPI)를 볼 수 있음"]], cls="tb", w=(60,)), "")
    p.text(676, 704, 676, "자주 나오는 실패 코드", "h")
    p.text(676, 734, 676, T([["401", "<code>auth.required</code>", "로그인이 필요함"], ["403", "<code>residency.not_eligible</code>", "국내 거주·한국 국적이라 예약할 수 없음"], ["404", "<code>not_found</code>", "없거나 내 것이 아님"],
                              ["409", "<code>booking.time_conflict</code>", "내 다른 예약과 60분 이내로 겹침"], ["422", "<code>validation · consent.required</code>", "입력이 틀림 · 필요한 동의가 없음"], ["429", "<code>rate_limited</code>", "너무 자주 부름"]], cls="tb", w=(44, 270)), "")
    return p


def api_spec():
    p = Page("4-2", "요청 / 응답 명세", "핵심 API 6개. 가상 데이터로 실제 호출한 결과를 줄여 적음 (…은 생략)", "근거: 로컬 서버 호출 결과 · booking/schemas_patient.py · chatbot/router.py · ai/agent/schemas.py")
    def s(x, y, w, n, method, path, who, desc, req, res, err):
        p.text(x, y, w, f'<div style="font-size:16px;font-weight:800">{n}. {desc} <span style="font-size:13px;font-weight:500;color:#4a5b75">{who}</span></div><div style="margin:3px 0 5px;white-space:nowrap"><span class="m {method}">{method}</span> <code style="font-size:{12.2 if len(path) > 46 else 13.5}px;white-space:nowrap">{path}</code></div>'
               f'<div class="sm"><b>요청</b></div><pre>{req}</pre><div class="sm" style="margin-top:4px"><b>응답</b></div><pre>{res}</pre><div class="sm" style="margin-top:4px"><b>실패</b> {err}</div>', "")
    s(48, 94, 420, 1, "POST", "/auth/patient/login", "로그인 없이", "환자 로그인", '{ "email": "demo-patient@example.com",\n  "password": "••••••••" }', '200\n{ "access_token": "eyJhbGciOi…",\n  "token_type": "bearer" }', "401 이메일·비밀번호 틀림 · 429 15분 동안 5번 실패")
    s(48, 378, 420, 2, "GET", "/hospitals/{hospital_id}", "로그인 없이", "병원 상세", "본문 없음. 예: /hospitals/9001", '200\n{ "id": 9001,\n  "name_ko": "예시 피부과의원 (가상)",\n  "sggu": "대구중구", "can_request": true,\n  "departments": ["dermatology", "plastic"],\n  "hours": [{ "day": "mon", "state": "open",\n    "open_time": "10:00:00",\n    "close_time": "19:00:00",\n    "source": "demo (가상 데이터)",\n    "checked_at": "2026-12-03T…Z" }, …] }', "404 없거나 유치 등록이 안 된 병원")
    s(490, 712, 420, 4, "POST", "/me/booking-requests/{request_id}/accept", "환자", "제안 시간 수락", "본문 없음", '200 { "status": "confirmed",\n      "confirmed_slot": "2026-12-14T02:00:00Z", … }', "409 제안된 상태가 아님")
    s(490, 94, 420, 3, "POST", "/hospitals/{hospital_id}/booking-requests", "환자", "예약 요청 보내기", '{ "department_code": "dermatology",      필수\n  "preferred_slots": ["2026-12-14T01:30:00Z"],  1~3개\n  "patient_timezone": "Asia/Taipei",     필수\n  "lang": "zh-TW", "nationality": "TW",  필수\n  "contact_method": "email",             필수\n  "residency": "short_term",             필수\n  "message": "我想諮詢雷射淨膚。",           선택\n  "health_info": null,                   선택\n  "consents": [\n    { "kind": "privacy", "version": "2026-11-03" },\n    { "kind": "overseas_transfer",\n      "version": "2026-11-18" }] }', '201\n{ "id": "c37a18e8-…", "hospital_id": 9001,\n  "status": "pending",\n  "message_original": "我想諮詢雷射淨膚。",\n  "message_translated": "레이저 피부 정화 상담을\n    받고 싶습니다.",\n  "confirmed_slot": null,\n  "replies": [], "questions": [], … }', "403 국내 거주·한국 국적, 요청을 안 받는 병원<br>409 시간이 겹침, 같은 날 같은 병원, 처리 전 요청 5건<br>422 동의 없음: <code>{\"code\":\"consent.required\",<br>\"detail\":{\"missing\":[\"privacy\"]}}</code>")
    s(932, 94, 420, 5, "POST", "/tenant/booking-requests/{request_id}/{action}", "병원 직원", "예약 처리", 'action: confirm · propose · reject\n        visited · no_show · paid\npropose { "slot": "2026-12-14T02:00:00Z" }\nreject  { "reason": "fully_booked" }\npaid    { "amount": 200000, "method": "card" }', '200 { "id": "c37a18e8-…", "status": "proposed",\n      "confirmed_slot": "2026-12-14T02:00:00Z", … }', "404 다른 병원 요청 · 409 정해진 길에 없는 변경<br><code>{\"code\":\"booking.invalid_transition\",<br>\"detail\":{\"from\":\"confirmed\",\"action\":\"propose\"}}</code>")
    s(932, 446, 420, 6, "POST", "/chatbot/ask/stream", "환자", "챗봇에 묻기", '{ "session_id": null,      비우면 새 대화\n  "message": "토요일에 진료하는 중구 피부과",\n  "language": "ko" }        1,000자까지', '200 (한 줄에 JSON 하나씩, NDJSON)\n{"type":"status","step":"thinking"}\n{"type":"status","step":"search_hospitals"}\n{"type":"delta","text":"중구에서 토요일에…"}\n{"type":"done","response":{\n  "session_id":"…", "text":"…",\n  "cards":[{"type":"hospital_list","data":{…}}],\n  "ai_generated":true, "blocked":false,\n  "medical_notice":false}}', "429 1분 10번·하루 150번 초과 · 503 LLM 3곳 모두 실패<br>흐름이 시작된 뒤의 실패는 <code>{\"type\":\"error\", …}</code> 줄로 옴")
    return p


# ------------------------------------------------------------------ 5. AI 설계
def ai():
    p = Page("5", "AI 에이전트 설계", "LLM은 고르고 쓰기만 한다. 위험한 것은 코드가 먼저, 결정은 사람이", "근거: ai/agent · ai/llm · backend/src/modules/chatbot · agent · docs/챗봇-DeepSeek-평가-2026-12-03.md")
    p.text(170, 92, 830, "환자 챗봇", "h c", "font-size:17px"); p.text(1040, 92, 312, "병원 직원 AI 보조", "h c", "font-size:17px")
    rows = [("화면", "web-platform", 120, 84), ("백엔드", "modules", 220, 92), ("오케스트레이터", "orchestrator.py", 330, 118), ("도구", "agent/tools", 466, 96), ("LLM 계층", "ai/llm", 580, 84)]
    for t, d, y, h in rows:
        p.zone(48, y - 6, 1304, h + 12); p.text(58, y + h / 2 - 20, 118, f"<b style='font-size:15px;color:#172b4d'>{t}</b><br><code style='color:#5b6a80;font-size:12px'>{d}</code>", "")
    f = lambda s: f"<span style='font-size:13.5px;line-height:1.38;display:block'>{s}</span>"
    p.box(180, 120, 260, 84, "AI 상담 창", f("답이 쓰이는 대로 보임 · 카드<br>\"병원 찾는 중\" 진행 표시"), "blue c"); p.box(740, 120, 260, 84, "화면 따라가기", f("예약 화면을 열어 아는 칸을 채움<br>빈칸·동의·보내기는 환자가 직접"), "blue c")
    p.box(1040, 120, 300, 84, "병원 대시보드", f("[AI 초안] 상담 답장 · [AI 요약] 사후관리<br>환자 글 번역"), "green c")
    p.box(180, 220, 260, 92, "챗봇 API", f("<code>/ask</code> · <code>/ask/stream</code> · <code>/sessions</code><br>환자 토큰 확인"), "c"); p.box(460, 220, 260, 92, "ChatService", f("호출 횟수 제한 · 입력 검사<br>대화 주인 확인 · 카드 검사"), "c"); p.box(740, 220, 260, 92, "SessionStore", f("가린 대화와 상태만 저장<br>도구 결과는 저장 안 함 · 30일 뒤 삭제"), "c")
    p.box(1040, 220, 300, 92, "직원 AI API", f("직원 토큰 · 자기 병원 글만<br>해외 AI 번역에 동의한 글만"), "c")
    steps = [("① 안전 검사", "응급은 119 안내<br>개인정보 가림<br>의료 판단 표시", "red"), ("② 언어 확인", "6개 언어가 아니면<br>고정 안내로 끝", ""), ("③ 맥락 구성", "규칙 + 최근 대화<br>40개 + 언어", ""), ("④ 도구 루프", "LLM이 도구 선택<br>결과를 보고 다시<br>최대 5번 · 45초", "solid"), ("⑤ 카드 만들기", "도구 결과로 코드가<br>만듦 (LLM 아님)", ""), ("⑥ 번역 · 답", "언어가 다르면<br>1번 번역<br>답 + 카드", "")]
    for i, (t, d, c) in enumerate(steps):
        p.box(180 + i * 138, 330, 130, 118, f"<span style='font-size:15px'>{t}</span>", f(d), c + " c")
        if i:
            p.arrow([(172 + i * 138, 389), (180 + i * 138, 389)])
    p.box(1040, 330, 300, 118, "안전 처리 (같은 코드)", f("개인정보를 가린 뒤 전송<br>응급·의료 판단 표현에는 주의 문장<br>금액이 든 문장은 코드가 뺌"), "red c")
    c12 = lambda s: f"<span style='font-size:13px;line-height:1.4;display:block'>{s}</span>"
    p.box(180, 466, 268, 96, "찾기 6", c12("진료과 안내 · 병원 검색 · 조건 맞춤 제안<br>병원 상세 · 가격 · 안내 문서"), "vio c"); p.box(456, 466, 192, 96, "예약 3 (초안까지)", c12("가능 시간 · 요청서 초안<br>내 예약 보기"), "vio c"); p.box(664, 466, 192, 96, "기록·후속 3", c12("체류 형태 기록 · 병원 질문<br>초안 · 사후관리 열기"), "vio c"); p.box(864, 466, 136, 96, "데이터", c12("병원 DB<br>예약 DB"), "c")
    p.box(1040, 466, 300, 96, "직원 보조 도구 2", c12("상담 답장 초안 · 사후관리 요약과 키워드<br>결과는 직원이 고쳐서 보냄 (자동 전송 없음)"), "vio c")
    p.box(180, 580, 220, 84, "LLMClient", f("모든 호출이 지나가는 곳<br>사용량 기록"), "vio c")
    for i, (t, d) in enumerate([("1. DeepSeek V4.1 Flash", "OpenRouter · 입력을<br>수집하는 서버 제외"), ("2. Nemotron 3.5", "NVIDIA 체험 API"), ("3. Gemini 3.5 Flash", "Google 무료 키")]):
        p.box(440 + i * 194, 580, 180, 84, f"<span style='font-size:14.5px'>{t}</span>", f(d), "vio c")
    p.box(1040, 580, 300, 84, "<span style='font-size:15px'>넘어가는 규칙</span>", f("한도 초과·키 문제 → 바로 다음 모델<br>서버 오류·시간 초과 → 다시 시도 뒤 다음<br>그 밖의 요청 오류 → 바로 실패"), "c")
    N = lambda x, y, n: p.tags.append(f'<div class="abs num" style="left:{x - 10}px;top:{y - 10}px">{n}</div>')
    p.arrow([(310, 204), (310, 220)], "b"); N(328, 212, 1); p.arrow([(440, 266), (460, 266)]); p.arrow([(720, 266), (740, 266)], both=True)
    p.arrow([(590, 312), (590, 321), (245, 321), (245, 330)]); N(420, 321, 2)
    p.arrow([(630, 448), (630, 457), (314, 457), (314, 466)], "v"); p.arrow([(630, 448), (630, 457), (554, 457), (554, 466)], "v"); p.arrow([(690, 448), (690, 457), (758, 457), (758, 466)], "v"); N(590, 457, 3); p.arrow([(856, 514), (864, 514)])
    p.arrow([(656, 448), (656, 567), (290, 567), (290, 580)], "v", both=True); N(520, 567, 4)
    p.arrow([(400, 622), (440, 622)], "v"); p.arrow([(620, 622), (634, 622)], "v", dash=True); p.arrow([(814, 622), (828, 622)], "v", dash=True); N(627, 602, 5); N(821, 602, 5)
    p.arrow([(1000, 389), (1014, 389), (1014, 162), (1000, 162)], "k", dash=True); N(1014, 320, 6)
    for a, b in ((204, 220), (312, 330), (448, 466)):
        p.arrow([(1190, a), (1190, b)], "g")
    p.arrow([(1190, 562), (1190, 574), (360, 574), (360, 580)], "g"); N(1100, 574, 7)
    p.text(48, 682, 600, T([["1", "환자가 질문을 보냄. 로그인한 환자만 쓸 수 있음"], ["2", "서비스가 횟수·주인을 확인한 뒤 넘김. 응급이면 ①에서 LLM 없이 끝"], ["3", "LLM이 고른 도구를 코드가 실행. 숫자와 병원 정보는 도구 결과에서만 나옴"], ["4", "도구 루프가 LLM을 부르고 답을 받음 (개인정보를 가린 글만)"],
                             ["5", "앞 모델이 멈추면 다음 모델이 이어서 답함"], ["6", "답과 카드를 화면으로. 예약 카드를 누르면 예약 화면이 채워짐"], ["7", "병원 쪽 초안·요약·번역도 같은 LLM 계층을 씀"]], ["번호", "하는 일"], "tb", (36,)), "")
    p.text(672, 682, 330, T([["진단·효과·부작용", "병원 상담으로 안내"], ["병원 순위·실력 비교", "언어·날짜·지역만 봄"], ["가격·시간 지어내기", "없으면 \"정보 없음\""], ["예약 제출·확정", "제출 환자, 시간 병원"], ["비자 판단", "대사관·영사관 안내"]], ["AI가 하지 않는 일", "대신"], "tb"), "")
    p.text(1026, 682, 326, T([["맞는 도구 고르기", "<b>26 / 27</b>"], ["찾기~예약 시나리오", "<b>12 / 12</b>"], ["빈칸 한 번에 묻기", "<b>4 / 4</b>"], ["국내 거주 예약 막기", "<b>6 / 6</b>"], ["대화 8번 시간", "<b>35초</b> (1회)"]], ["평가 (DeepSeek, 12/3)", "결과"], "tb"), "")
    p.text(672, 880, 680, "평가는 가상 데이터로 함. 같은 시나리오를 Nemotron은 6번 재서 48~267초 걸림. 실선은 호출, 점선은 대체·결과.", "sm")
    return p


# ------------------------------------------------------------------ 부록
def pack(blocks, height, gap=12):
    """(높이, html) 묶음을 차례로 단에 채움"""
    cols, cur, used = [], [], 0
    for h, b in blocks:
        if cur and used + h > height:
            cols.append(cur); cur, used = [], 0
        cur.append(b); used += h + gap
    return cols + [cur]


def app_db():
    order = [t for t in TABLES if t not in ("booking_requests", "booking_events", "consents")]
    cols = [[0, []] for _ in range(6)]  # 큰 테이블부터 빈자리에 넣고, 단 안에서는 원래 순서로
    for t in sorted(order, key=lambda t: -len(DB[t]["cols"])):
        h = 34 + 20 * len(DB[t]["cols"])
        c = next(c for c in cols if c[0] + h <= 838)
        c[0] += h; c[1].append(t)
    cols = [[table_block(t, 640) for t in sorted(c[1], key=order.index)] for c in sorted(cols, key=lambda c: min(order.index(t) for t in c[1]))]
    out = []
    for i in range(0, len(cols), 2):
        p = Page("부록 A", "테이블 정의서", f"전체 {len(DB)}개 중 {len(order)}개 (예약 요청서·상태 이력·동의 기록은 3-3). 왼쪽부터 컬럼 · 자료형 · 키 · 필수 · 설명", "근거: backend/src/modules/*/models.py에서 자동 추출")
        for j, c in enumerate(cols[i:i + 2]):
            p.html.append(f'<div class="col" style="left:{48 + j * 664}px;width:640px">' + "".join(f'<div class="blk" style="margin-bottom:10px">{b}</div>' for b in c) + "</div>")
        out.append(p)
    return out


def app_api():
    g = "66px 412px 56px 244px 1fr 116px 40px"
    blocks = []
    for name, _, rows in sorted(APIS, key=lambda a: 3.5 if a[0] == "시스템" else [x[0] for x in APIS].index(a[0])):  # 짧은 묶음은 첫 쪽 빈자리에
        h, px = f'<div class="rh"><b>{name}</b><span>{len(rows)}개</span></div>', 24
        for m, u, d, r in rows:
            a = API[(m, u)]
            q = ", ".join(a["body"]) or ("?" + ", ".join(a["query"]) if a["query"] else "-")
            lines = -(-len(q) // 45); rh = 20 if lines < 2 else 16 * lines + 4; px += rh
            h += f'<div class="row" style="grid-template-columns:{g};height:{rh}px"><span><span class="m {m.split("/")[0]}">{"<i style='font-style:normal;font-size:8.5px'>GET·POST</i>" if "/" in m else m}</span></span><code>{u}</code><span>{"-" if a["auth"] == "-" else a["auth"]}</span><span>{d}</span><code style="color:#3a4a63;white-space:normal;line-height:15px">{q}</code><span>{r}</span><span>{a["status"]}</span></div>'
        blocks.append((px, h))
    out = []
    for c in pack(blocks, 826):
        p = Page("부록 B", "API 목록", f"전체 {len(API)}개 · 주소 앞에 /api/v1 · * 필수 · ? 주소 뒤에 붙이는 조건", "근거: FastAPI 라우터와 OpenAPI 명세에서 자동 추출")
        p.html.append(f'<div class="abs row" style="left:48px;top:90px;width:1304px;grid-template-columns:{g};font-weight:700;border:0"><span>방식</span><span>경로</span><span>권한</span><span>하는 일</span><span>요청 값</span><span>응답</span><span>성공</span></div>')
        p.html.append('<div class="col" style="left:48px;width:1304px;top:114px">' + "".join(f'<div class="blk">{b}</div>' for b in c) + "</div>")
        out.append(p)
    return out


def check():  # 설명이 코드와 어긋나면 멈춤
    assert set(DB) == set(TABLES), set(DB) ^ set(TABLES)
    for t, v in DB.items():
        names = {c["name"] for c in v["cols"]}
        assert not set(TABLES[t][2]) - names, (t, set(TABLES[t][2]) - names)
    assert set(API) == {(m, u) for _, _, r in APIS for m, u, _, _ in r}


check()
A, B = app_db(), app_api()
main = [cover(), arch(), stack(), ia(), flow(), ui_patient(), ui_hospital(), erd(), supa(), db_core(), api_list(), api_spec(), ai()]
pages = main + A + B
n = len(main)
toc = [("1. 시스템 아키텍처 설계서", "구성도 · 기술 스택 · 보안", "2~3"), ("2. 화면 설계서", "메뉴 구조(IA) · 화면 흐름 · 화면별 UI와 동작", "4~7"), ("3. DB 설계서", "ERD · 실제 DB 스키마 · 핵심 테이블 정의서", "8~10"),
       ("4. 인터페이스(API) 설계서", "내·외부 연계 목록 · 요청/응답 명세", "11~12"), ("5. AI 설계", "챗봇과 병원 직원 보조", "13"), ("부록", "A 테이블 정의서 전체 · B API 목록 전체", f"{n + 1}~{len(pages)}")]
main[0].html[main[0].toc] = '<div class="abs" style="left:48px;top:732px;width:820px">' + T([[a, b, c + "쪽"] for a, b, c in toc], cls="tb", w=(240,)) + "</div>"
html = (f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>메디대구 설계도</title><style>{CSS}</style></head><body>'
        + "\n".join(p.render(i + 1, len(pages)) for i, p in enumerate(pages)) + "</body></html>")
src = OUT / "메디대구-설계도.html"
src.write_text(html, encoding="utf-8")
subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={OUT / '메디대구-설계도.pdf'}", src.as_uri()], check=True, capture_output=True)
print("ok", len(pages), "쪽", OUT)
