"""팀 숙지 자료(과정편) 그림 생성 — SVG 8장.

실행: python3 발표/숙지자료-그림/_src/make_figs.py
숫자는 모두 원본 문서에서 옮김 (각 그림의 SRC 줄 참고). 색은 발표 시각자료와 같은 계열.
"""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent
FONT = "Pretendard, 'Apple SD Gothic Neo', 'Malgun Gothic', 'Noto Sans KR', sans-serif"
INK, MUTED, LINE, BG = "#1b2433", "#667085", "#d0d5dd", "#f6f7f9"
ACC, ACC_S = "#1f6feb", "#e8f0fe"
GOOD, GOOD_S = "#1a7f37", "#e6f4ea"
BAD, BAD_S = "#cf222e", "#fdecec"
WARN, WARN_S = "#b54708", "#fff4e5"
PUR, PUR_S = "#6e40c9", "#f1ebfb"


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def t(x, y, s, size=13, color=INK, weight=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" '
            f'text-anchor="{anchor}" {extra}>{esc(s)}</text>')


def rect(x, y, w, h, fill, stroke="none", rx=8, sw=1, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>'


def save(name, w, h, body, title, src):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
           f'font-family="{FONT}">\n<rect width="{w}" height="{h}" fill="#ffffff"/>\n'
           + t(24, 34, title, 18, INK, 800) + "\n" + body + "\n"
           + t(24, h - 14, "출처: " + src, 11, MUTED) + "\n</svg>\n")
    (OUT / name).write_text(svg, encoding="utf-8")
    print("saved", name)


ARROW = ('<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
         f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{MUTED}"/></marker></defs>')


# ------------------------------------------------------------------ 01 전체 타임라인
def fig01():
    import datetime as dt
    d0, d1 = dt.date(2026, 10, 27), dt.date(2026, 12, 5)
    X0, X1 = 170, 1120
    days = (d1 - d0).days

    def X(m, d):
        return X0 + (dt.date(2026, m, d) - d0).days / days * (X1 - X0)

    lanes = [
        ("기획·방향", ACC, ACC_S, [((10, 28), (10, 30), "주제 고르기 (후보 3개)"), ((11, 5), (11, 10), "방향 다시 잡기 → AI 유치 플랫폼")]),
        ("데이터·규제", PUR, PUR_S, [((10, 28), (11, 18), "병원·진료시간·가격 데이터 (159곳 채움 11/18)"), ((10, 29), (11, 17), "규제 질의 → 회신 11/17")]),
        ("고객·문제", WARN, WARN_S, [((11, 2), (11, 9), "지역 자산 · 페르소나 · 여정지도"), ((11, 12), (11, 23), "페인포인트 · VOC 검수 15차")]),
        ("산업·경쟁", WARN, WARN_S, [((11, 10), (11, 13), "밸류체인"), ((11, 13), (11, 20), "경쟁사 · 포지셔닝 맵")]),
        ("BM·돈", GOOD, GOOD_S, [((11, 12), (11, 18), "BM 캔버스 · 레드팀 · 요금 v4"), ((11, 18), (11, 30), "시장 규모 v2 → v2.1"), ((11, 20), (12, 2), "수익 시뮬레이션 v1 → v5.1")]),
        ("병원 데려오기", GOOD, GOOD_S, [((11, 20), (11, 30), "B2B 영업 · 마케팅 · MGM")]),
        ("서비스 개발", INK, "#eef0f3", [((10, 30), (12, 1), "환자 웹 (6개 언어)"), ((11, 9), (12, 1), "AI 챗봇 · 평가"), ((11, 12), (11, 27), "병원 대시보드")]),
        ("마무리", BAD, BAD_S, [((11, 30), (12, 1), "대구-부산 격차"), ((12, 1), (12, 4), "시각자료 · 리허설")]),
    ]
    body = [ARROW]
    top = 70
    # 주 눈금
    for m, d in [(10, 28), (11, 2), (11, 9), (11, 16), (11, 23), (11, 30), (12, 4)]:
        x = X(m, d)
        body.append(f'<line x1="{x:.0f}" y1="{top}" x2="{x:.0f}" y2="{top + 30 + len(lanes) * 62 + 30}" stroke="{LINE}" stroke-dasharray="3 4"/>')
        body.append(t(x, top + 12, f"{m}/{d}", 12, MUTED, 600, "middle"))
    y = top + 30
    for name, c, cs, bars in lanes:
        body.append(t(24, y + 26, name, 14, c, 800))
        # 겹치는 막대는 두 줄로
        rows = []
        for (a, b, label) in bars:
            xa, xb = X(*a), X(*b) + 10
            tw = sum(12.5 if ord(ch) > 0x2000 else 7 for ch in label) + 18
            if xb - xa < tw:
                xb = xa + tw
            if xb > 1190:
                xa, xb = xa - (xb - 1190), 1190
            row = 0
            while any(not (xa >= r[1] + 4 or xb <= r[0] - 4) for r in rows if r[2] == row):
                row += 1
            rows.append((xa, xb, row))
            yy = y + 4 + row * 27
            body.append(rect(round(xa), yy, round(xb - xa), 22, cs, c, 6))
            tx = xa + 8
            body.append(t(round(tx), yy + 16, label, 12, c, 700))
        y += max(62, (max(r[2] for r in rows) + 1) * 27 + 10)
    # 발표 마일스톤
    ms = [((10, 28), "주제 후보"), ((10, 30), "주제 확정"), ((11, 4), "진행"), ((11, 9), "진행"), ((11, 13), "진행"),
          ((11, 18), "중간 피치"), ((11, 27), "진행"), ((12, 4), "최종")]
    yb = y + 8
    body.append(t(24, yb + 18, "발표", 14, MUTED, 800))
    for (m, d), lab in ms:
        x = X(m, d)
        body.append(f'<path d="M{x:.0f},{yb + 2} l8,10 l-8,10 l-8,-10 z" fill="{INK if lab == "최종" else MUTED}"/>')
        body.append(t(x, yb + 38, lab, 11, MUTED, 600, "middle"))
    h = yb + 70
    save("01_전체-타임라인.svg", 1200, h, "\n".join(body), "메디대구 프로젝트 타임라인 (10/28 → 12/4)",
         "git 기록 · docs/팀-활동-정리.md · subject/progress.md · 발표/발표자료-* (기간은 커밋 기준, 대략)")


# ------------------------------------------------------------------ 02 방향 변천
def fig02():
    steps = [("10/28", "다국어 병원 안내", "가격·진료시간 + 지도", MUTED, BG),
             ("10/29~30", "+ 병원 예약 요청 도구", "구독료 + 광고 (수수료 X)", MUTED, BG),
             ("11/5", "병원용 B2B 구독", "강사 피드백: 차별점 없음", WARN, WARN_S),
             ("11/9", "전환안 검토", "서문시장 패브릭 주문 에이전트", BAD, BAD_S),
             ("11/10", "AI 의료관광·유치 플랫폼", "챗봇 → 예약 → 사후관리 + 수수료", ACC, ACC_S)]
    body = [ARROW]
    x, w, g = 24, 214, 22
    for i, (d, a, b, c, cs) in enumerate(steps):
        bx = x + i * (w + g)
        body.append(rect(bx, 60, w, 110, cs, c, 10, 2 if i == 4 else 1))
        body.append(t(bx + 14, 86, d, 13, c, 800))
        body.append(t(bx + 14, 116, a, 15, INK, 800))
        body.append(t(bx + 14, 142, b, 12, MUTED))
        if i < 4:
            body.append(f'<line x1="{bx + w + 2}" y1="115" x2="{bx + w + g - 2}" y2="115" stroke="{MUTED}" stroke-width="2" marker-end="url(#a)"/>')
    body.append(t(24, 205, "왜 바꿨나: 정보만으로는 환자도 병원도 끝까지 가지 않음 → 찾기·예약·사후관리를 한 흐름으로 잇고, 결제된 진료에서 수수료", 13, INK, 600))
    body.append(t(24, 228, "전제: \"등록 외국인환자 유치사업자\"라고 가정하고 설계·시연 (진료정보 제공도 유치행위가 될 수 있어 등록이 전제 — 11/9 규제 검토)", 12, MUTED))
    save("02_방향-변천.svg", 1200, 260, "\n".join(body), "서비스 방향이 바뀐 과정",
         "subject/subject.md · 발표/발표자료-10.30·11.09 · research/의료관광/방향성-검토-플랫폼-샌드박스.md")


# ------------------------------------------------------------------ 03 VOC 검수 곡선
def fig03():
    pts = [(1, 30, "유튜브 등"), (2, 50, ""), (3, 30, ""), (4, 60, ""), (5, 60, ""), (6, 40, ""), (7, 53, ""), (8, 100, ""),
           (9, 20, "틱톡"), (10, 55, ""), (11, 65, ""), (12, 55, ""), (13, 45, ""), (14, 60, ""), (15, 15, "Threads·FB")]
    X0, X1, Y0, Y1 = 80, 1090, 320, 90

    def X(i):
        return X0 + (i - 1) / 14 * (X1 - X0)

    def Y(v):
        return Y0 - v / 100 * (Y0 - Y1)

    body = [ARROW]
    # 기준선 75%
    body.append(f'<line x1="{X0}" y1="{Y(75):.0f}" x2="{X1}" y2="{Y(75):.0f}" stroke="{GOOD}" stroke-dasharray="6 5"/>')
    body.append(t(X(9) - 20, Y(75) - 6, "통과 기준 (불일치 5건 이하 ≈ 75%)", 12, GOOD, 700, "start"))
    for v in (0, 50, 100):
        body.append(f'<line x1="{X0}" y1="{Y(v):.0f}" x2="{X1}" y2="{Y(v):.0f}" stroke="{LINE}"/>')
        body.append(t(X0 - 10, Y(v) + 4, f"{v}%", 11, MUTED, 400, "end"))
    # 구간 배경
    for a, b, lab, cs in [(1, 8, "① 유튜브·대만·인스타 (1~8차, 11/13~17)", ACC_S), (9, 14, "② 틱톡 (9~14차, 11/18~19)", WARN_S),
                          (15, 15, "③ Threads·FB (15차)", PUR_S)]:
        xa, xb = X(a) - 30, X(b) + (80 if a == 15 else 30)
        body.append(rect(round(xa), 50, round(xb - xa), 280, cs, "none", 8, 1, 'opacity="0.6"'))
        body.append(t(round(xa) + 8, 68, lab, 12, INK, 700))
    for seg in [pts[0:8], pts[8:14], pts[14:15]]:
        d = " ".join(f"{'M' if k == 0 else 'L'}{X(i):.0f},{Y(v):.0f}" for k, (i, v, _) in enumerate(seg))
        body.append(f'<path d="{d}" fill="none" stroke="{ACC}" stroke-width="2.5"/>')
    for i, v, _ in pts:
        c = GOOD if v >= 75 else ACC
        body.append(f'<circle cx="{X(i):.0f}" cy="{Y(v):.0f}" r="6" fill="#fff" stroke="{c}" stroke-width="3"/>')
        body.append(t(X(i), Y(v) - 12, f"{v}%", 11, c, 700, "middle"))
        body.append(t(X(i), Y0 + 20, f"{i}차", 11, MUTED, 600, "middle"))
    notes = [(8, "규칙 v6 · 처음 통과 (20/20)", 0), (14, "12/20 · 팀 결정으로 채택", 0), (15, "3/20 → 판정자 최종 판정", 18)]
    for i, s, dy in notes:
        body.append(t(X(i), Y0 + 40 + dy, s, 11, INK, 700, "middle"))
    body.append(t(24, 412, "읽는 법: Claude가 분류한 댓글 10~30건을 사람이 따로 판정 → 네 칸(원인·단계·유형·강도)이 모두 같으면 '일치'. 틀린 이유를 규칙(v1 → v6)에 넣고 다시 분류", 12, MUTED))
    save("03_VOC-사람검수-곡선.svg", 1200, 440, "\n".join(body), "VOC 사람 검수 15차 — 일치율이 오르기까지",
         "painpoint/voc_review.md (회차별 완전 일치) · painpoint/voc_rules.md v1~v6")


# ------------------------------------------------------------------ 04 밸류체인 7단계
def fig04():
    st = ["수요", "정보·비교", "상담·유치", "비자·이동", "진료·체류", "정산", "사후·환류"]
    ours = {1, 2, 4, 5, 6}  # 0-index: 정보·비교, 상담·유치, 진료·체류(방문), 정산, 사후
    pain = {1: "B1 진료시간 빈칸 26.1%\nB3 상세 정보 7/161곳", 2: "B2 병원 응답 대기 [가정]", 5: "정산 근거를 병원이 쥠", 6: "귀국 후 단절"}
    fix = {1: "공공데이터 + 출처·확인일\n(★ 우선 기회 O1)", 2: "챗봇 → 요청서 초안\nAI 요약·답장 초안 (O2)", 4: "알림 · 길찾기",
           5: "결제 확인된 진료비 × 요율", 6: "사후관리 채팅 · 번역"}
    body = [ARROW]
    w, g, x0 = 150, 16, 24
    for i, s in enumerate(st):
        bx = x0 + i * (w + g)
        on = i in ours
        body.append(rect(bx, 60, w, 46, ACC if on else BG, ACC if on else LINE, 23 if False else 8))
        body.append(t(bx + w / 2, 89, s, 15, "#fff" if on else MUTED, 800, "middle"))
        if i < 6:
            body.append(f'<line x1="{bx + w + 1}" y1="83" x2="{bx + w + g - 1}" y2="83" stroke="{MUTED}" stroke-width="1.5" marker-end="url(#a)"/>')
        if i in pain:
            body.append(rect(bx, 122, w, 62, BAD_S, BAD, 6))
            for k, ln in enumerate(pain[i].split("\n")):
                body.append(t(bx + 8, 142 + k * 17, ln, 11, BAD, 700))
        if i in fix:
            body.append(rect(bx, 196, w, 62, GOOD_S, GOOD, 6))
            for k, ln in enumerate(fix[i].split("\n")):
                body.append(t(bx + 8, 216 + k * 17, ln, 11, GOOD, 700))
    body.append(t(24, 288, "파란 칸 = 메디대구가 닿는 단계 · 빨강 = 지금의 병목·비용 · 초록 = 메디대구가 푸는 방법 (비자·이동은 범위 밖, 11/12 결정)", 12, MUTED))
    save("04_밸류체인-7단계.svg", 1200, 320, "\n".join(body), "의료관광 산업 7단계와 메디대구가 서는 곳",
         "valuechain/step2-3_산업밸류체인.md · step4_네층맵.md · step5_분석.md 5-4절")


# ------------------------------------------------------------------ 05 포지셔닝 맵
def fig05():
    body = [ARROW]
    ox, oy = 60, 50  # 원본 좌표(640x420)를 옮겨 그림
    body.append(rect(ox + 330, oy + 72, 250, 134, ACC_S, ACC, 12, 1.5, 'stroke-dasharray="6 4"'))
    body.append(t(ox + 572, oy + 92, "빈자리 — 공공 근거 + 예약 연결", 13, ACC, 800, "end"))
    body.append(f'<line x1="{ox + 60}" y1="{oy + 210}" x2="{ox + 580}" y2="{oy + 210}" stroke="{LINE}"/>')
    body.append(f'<line x1="{ox + 320}" y1="{oy + 40}" x2="{ox + 320}" y2="{oy + 380}" stroke="{LINE}"/>')
    body.append(f'<line x1="{ox + 60}" y1="{oy + 380}" x2="{ox + 586}" y2="{oy + 380}" stroke="{MUTED}" stroke-width="1.5" marker-end="url(#a)"/>')
    body.append(f'<line x1="{ox + 60}" y1="{oy + 380}" x2="{ox + 60}" y2="{oy + 30}" stroke="{MUTED}" stroke-width="1.5" marker-end="url(#a)"/>')
    body.append(t(ox + 62, oy + 400, "병원·제휴처가 올린 정보 (광고·상품가)", 12, MUTED))
    body.append(t(ox + 580, oy + 400, "공공데이터·공식 목록", 12, MUTED, 400, "end"))
    body.append(t(ox + 320, oy + 420, "정보 근거 →", 13, INK, 700, "middle"))
    body.append(t(ox + 52, oy + 376, "정보만", 12, MUTED, 400, "end"))
    body.append(t(ox + 52, oy + 50, "예약까지", 12, MUTED, 400, "end"))
    body.append(t(ox + 20, oy + 210, "연결 깊이 →", 13, INK, 700, "middle", f'transform="rotate(-90 {ox + 20} {oy + 210})"'))
    pts = [(122, 88, "② 강남언니 UNNI", "직접 · 광고·이벤트가", "start"), (164, 142, "③ 크리에이트립", "간접 · 여행 예약 상품", "start"),
           (221, 60, "① 트립닥", "직접 · 병원 무료", "start"), (195, 292, "⑤ 현상 유지", "지인·검색 → 직접 연락", "start"),
           (518, 305, "④ 메디컬코리아", "공식 목록 · 예약 없음", "end")]
    for x, y, a, b, anc in pts:
        dx = 14 if anc == "start" else -14
        body.append(f'<circle cx="{ox + x}" cy="{oy + y}" r="9" fill="{MUTED}"/>')
        body.append(t(ox + x + dx, oy + y - 2, a, 13, INK, 700, anc))
        body.append(t(ox + x + dx, oy + y + 14, b, 11, MUTED, 400, anc))
    body.append(f'<circle cx="{ox + 497}" cy="{oy + 156}" r="13" fill="{ACC}"/>')
    body.append(t(ox + 477, oy + 154, "메디대구", 15, ACC, 800, "end"))
    body.append(t(ox + 477, oy + 170, "공공 출처 + 상담 예약", 11, ACC, 600, "end"))
    # 오른쪽 설명
    rx = 720
    lines = [("축은 근거로 정함", INK, 800), ("가로: 정보를 누가 만들었나 (병원·제휴처 ↔ 공공·공식)", MUTED, 400),
             ("세로: 어디까지 이어 주나 (정보만 ↔ 상담·예약·결제)", MUTED, 400), ("", INK, 400),
             ("점 위치는 팀 해석 [I]", WARN, 800), ("측정값이 아님 — 질문 나오면 이렇게 답하기", MUTED, 400), ("", INK, 400),
             ("위협", BAD, 800), ("트립닥이 진료시간 출처를 정리하면 빈자리가 좁아짐", MUTED, 400),
             ("→ 차별점을 '출처'만으로 두지 않고", MUTED, 400), ("   대구 등록 병원 관계 + 병원 대시보드로 보강", MUTED, 400)]
    for k, (s, c, wgt) in enumerate(lines):
        if s:
            body.append(t(rx, 110 + k * 24, s, 14 if wgt == 800 else 13, c, wgt))
    save("05_포지셔닝-맵.svg", 1200, 510, "\n".join(body), "포지셔닝 맵 — 대안 5개와 메디대구의 빈자리",
         "market/competitors.md 5절 · market/positioning_map.html (점 좌표 그대로)")


# ------------------------------------------------------------------ 06 요금안 변천
def fig06():
    steps = [("10/29", "구독료 + 광고", "병원 월 고정 구독 · 정보 웹 애드센스\n수수료 X (무등록 전제)", MUTED, BG),
             ("11/13", "수수료 OR 구독 (병원이 고름)", "레드팀: 구독이 싸서 모두 구독 고름\n→ 수익이 입점 수 × 구독료에서 멈춤", WARN, WARN_S),
             ("11/17", "v3.1 수수료 10% + 구독", "월 ₩69,000 / ₩99,000 (첫 3개월 무료)\n업계 공개 요율 15~25%와 비교 시작", WARN, WARN_S),
             ("11/18", "v4 등급형 회원 (최종)", "기본 무료 + 13% / 프리미엄 연 180만 + 8%\n결제 확인된 진료에만 · 11/24 기능 같음", ACC, ACC_S)]
    body = [ARROW]
    x, w, g = 24, 270, 30
    for i, (d, a, b, c, cs) in enumerate(steps):
        bx = x + i * (w + g)
        body.append(rect(bx, 60, w, 130, cs, c, 10, 2 if i == 3 else 1))
        body.append(t(bx + 14, 86, d, 13, c, 800))
        body.append(t(bx + 14, 114, a, 15, INK, 800))
        for k, ln in enumerate(b.split("\n")):
            body.append(t(bx + 14, 142 + k * 19, ln, 12, MUTED))
        if i < 3:
            body.append(f'<line x1="{bx + w + 3}" y1="125" x2="{bx + w + g - 3}" y2="125" stroke="{MUTED}" stroke-width="2" marker-end="url(#a)"/>')
    body.append(t(24, 222, "갈림점: 13% × 진료비 = 8% × 진료비 + 월 15만 → 진료비 월 300만 원 (1건 73만 원이면 약 월 4건) 넘으면 프리미엄이 이득", 13, INK, 700))
    body.append(t(24, 246, "상한 안전장치: 월 1건이어도 기본 13% / 프리미엄 28.5% → 의원 상한 30% 안 (병원 20%는 넘어서 회원비에서 차감)", 12, MUTED))
    save("06_요금안-변천.svg", 1200, 280, "\n".join(body), "요금안이 바뀐 과정 (금액은 모두 가정값)",
         "subject/progress.md 5절 · bm/redteam_log.md · bm/요금안-or-검토.md 결정 v4 · docs/subscription-plans.md")


# ------------------------------------------------------------------ 07 1건 진료비 153 → 73
def fig07():
    body = [ARROW]
    vals = [("처음", 153, "전국 1인 진료비 (기사)", "원문을 보니 '1인 1년 합계' + 전국 값", BAD),
            ("중간", 100, "보정 추정", "대구 값이 아니고 근거가 약함", WARN),
            ("지금", 73, "대구 진료과별 카드 실측", "67.0억 ÷ 9,165명 (SAM)", GOOD)]
    X0, scale = 300, 5.2
    for k, (lab, v, a, b, c) in enumerate(vals):
        y = 70 + k * 70
        body.append(t(24, y + 26, lab, 15, c, 800))
        body.append(t(80, y + 18, a, 13, INK, 700))
        body.append(t(80, y + 36, b, 12, MUTED))
        body.append(rect(X0, y + 6, round(v * scale), 34, c, "none", 6, 1, 'opacity="0.85"'))
        body.append(t(X0 + v * scale + 10, y + 29, f"{v}만 원", 16, c, 800))
    body.append(t(24, 300, "왜 중요한가: 손익을 가장 크게 흔드는 값 1위 (민감도). 153만 원으로 계산하면 수익이 두 배 넘게 부풀려짐", 13, INK, 700))
    save("07_1건-진료비-수정.svg", 1200, 330, "\n".join(body), "1건 진료비를 고친 과정 — 153만 → 100만 → 73만 원",
         "research/의료관광/카드데이터-153만원-근거.md · 시장규모-TAM-SAM-SOM.md 2절 · 최종발표-팀숙지자료.md 6-2절")


# ------------------------------------------------------------------ 08 수익 시뮬레이션 버전
def fig08():
    rows = [("v1", "11/20", "2년 · 8분기, 인건비 월 250만", None, "첫 모델"),
            ("v3", "11/20", "3년 · 연 단위, 인건비 4명 주4일×4시간(월 345.1만), 광고 월 15만", 967, ""),
            ("v4", "11/24", "요금 v4 '기능 같음' — 프리미엄 추가 서비스비 삭제", 1063, ""),
            ("v5", "11/30", "기본 병원 월 0.5 → 0.7건(3년차 0.9), 3년차 말 67 → 65곳", 3087, ""),
            ("v5.1", "12/2", "마케팅비 월 50만 고정 → 매출의 17 → 12 → 8%", 2991, "지금 기준")]
    body = []
    X0, scale = 860, 0.07
    body.append(t(860, 62, "3년차 연간 손익 (기준 시나리오)", 12, MUTED, 700))
    for k, (v, d, desc, y3, note) in enumerate(rows):
        y = 78 + k * 50
        cur = v == "v5.1"
        body.append(rect(24, y, 1150, 42, ACC_S if cur else BG, ACC if cur else "none", 8))
        body.append(t(40, y + 27, v, 16, ACC if cur else INK, 800))
        body.append(t(100, y + 27, d, 13, MUTED, 700))
        body.append(t(160, y + 27, desc, 13, INK))
        if y3 is None:
            body.append(t(X0, y + 27, "(2년 모델)", 12, MUTED))
        else:
            body.append(rect(X0, y + 10, round(y3 * scale), 22, GOOD, "none", 4))
            body.append(t(X0 + y3 * scale + 8, y + 27, f"+{y3:,}만", 13, GOOD, 800))
    body.append(t(24, 345, "v5.1 기준: 연간 손익 −3,595만 → −867만 → +2,991만 · 첫 흑자 Q8(2년차 4분기) · 필요 초기자금 6,080만 · 수식 검증 232/232", 13, INK, 700))
    save("08_수익시뮬레이션-버전.svg", 1200, 375, "\n".join(body), "수익 시뮬레이션이 바뀐 과정 (모두 추정)",
         "simulation/pnl_sim.md · git 기록 (ed6d8f5 · 1685f41 · 240deb7 · 87a68c8 · ff31870) · simulation/output/results.json")


if __name__ == "__main__":
    for f in (fig01, fig02, fig03, fig04, fig05, fig06, fig07, fig08):
        f()
