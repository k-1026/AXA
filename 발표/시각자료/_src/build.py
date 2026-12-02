# 최종 발표(12/4) 시각자료 생성 스크립트
# 실행: python3 발표/시각자료/_src/build.py  (저장소 루트에서)
# - 숫자는 출처 파일에서 그대로. 그래프(V2·V15)는 CSV/JSON을 직접 읽어 그림 (손으로 옮겨 적지 않음)
# - 결과: 발표/시각자료/NN_ID_이름.html (+ 같은 이름 .png, render.sh로 생성)
import csv, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
OUT = os.path.join(ROOT, '발표', '시각자료')
QR_SVG = os.path.join(OUT, '_src', 'qr-axa-tqse.svg')

CSS = """
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css');
:root{--bg:#f6f8fb;--surface:#fff;--surface-muted:#eef1f5;--border:#d7dce3;--text:#1f2933;--ink:#172b4d;--text-muted:#5b6673;
--accent:#1f6feb;--accent-soft:#e3edfd;--pain:#d6336c;--pain-soft:#fdeef3;--assume:#b26a00;--assume-soft:#fff6e5;--good:#2b8a3e;--good-soft:#ebf7ee;--neutral:#8a94a3;
--radius:16px;--font:'Pretendard Variable','Pretendard','Apple SD Gothic Neo','Malgun Gothic',system-ui,sans-serif}
*{box-sizing:border-box}html,body{margin:0}
body{background:var(--bg);font-family:var(--font);color:var(--text);-webkit-font-smoothing:antialiased;word-break:keep-all}
.panel{position:relative;padding:20px 24px 0;display:flex;flex-direction:column;overflow:hidden;background:var(--bg)}
.main{flex:1;min-height:0;display:flex;flex-direction:column;gap:12px}
.src{height:34px;display:flex;align-items:center;gap:10px;border-top:1px solid var(--border);font-size:11.5px;color:var(--text-muted);margin-top:12px}
.src b{color:var(--ink)}
.card{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);padding:16px 18px}
.grid{display:grid;gap:12px}
.tag{display:inline-block;padding:2px 9px;border-radius:999px;font-size:12px;font-weight:700}
.t-pain{background:var(--pain-soft);color:var(--pain)}.t-good{background:var(--good-soft);color:var(--good)}
.t-acc{background:var(--accent-soft);color:var(--accent)}.t-as{background:var(--assume-soft);color:var(--assume)}.t-neu{background:var(--surface-muted);color:var(--text-muted)}
.muted{color:var(--text-muted)}
.big{font-size:44px;font-weight:800;color:var(--ink);line-height:1.05;font-variant-numeric:tabular-nums;letter-spacing:-.01em}
.lbl{font-size:15px;font-weight:700;color:var(--ink);margin-top:8px}
.sub{font-size:13px;color:var(--text-muted);margin-top:4px;line-height:1.45}
table{width:100%;border-collapse:collapse;font-size:15px;background:var(--surface);border-radius:12px;overflow:hidden}
th,td{padding:10px 12px;border-bottom:1px solid var(--border);text-align:left;vertical-align:top;line-height:1.45}
th{color:var(--text-muted);font-weight:600;font-size:13px;background:var(--surface-muted)}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
.arrow{color:var(--neutral);font-weight:800}
"""

def fmt(n):
    return f"{int(round(n)):,}"

def page(fname, vid, title, w, h, inner, src):
    html = f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><title>{vid} {title}</title>
<style>{CSS}
body{{width:{w}px;height:{h}px}} .panel{{width:{w}px;height:{h}px}}</style></head>
<body><div class="panel" data-vid="{vid}"><div class="main">{inner}</div>
<div class="src"><b>{vid}</b><span>출처: {src}</span></div></div></body></html>
"""
    path = os.path.join(OUT, fname + '.html')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(html)
    MANIFEST.append((fname, w, h))

MANIFEST = []

# ---------------------------------------------------------------- 데이터
def region_series():
    path = os.path.join(ROOT, 'data', 'interim', '유입', '03_지역별.csv')
    d = {}
    with open(path, encoding='utf-8-sig') as f:
        for x in csv.DictReader(f):
            if x['표번호'] in ('2.13', '2.14') and x['항목'] == '실환자' and x['지표'] == '환자':
                d.setdefault(x['대상'], {})[int(x['연도'])] = int(float(x['값']))
    return d

def pnl_years():
    d = json.load(open(os.path.join(ROOT, 'simulation', 'output', 'results.json'), encoding='utf-8'))
    run = next(r for r in d['runs'] if r['scenario'] == '기준' and r['L_index'] == d['L_selected'])
    return d['version'], run['years'], run['summary']

def logo_svg(color='#1f6feb', h=96):
    w = h * 336 / 276
    return f'''<svg width="{w:.0f}" height="{h}" viewBox="0 0 336 276" aria-hidden="true"><g fill="none" stroke="{color}" stroke-width="24" stroke-linejoin="round">
<path d="M24 228V24l72 84 72-84v180"/><path d="M168 24h42a102 102 0 0 1 0 204h-18"/><circle cx="168" cy="228" r="24"/></g></svg>'''

# ---------------------------------------------------------------- 01 V1 표지
def v1():
    steps = [('찾기', '등록 병원 161곳 · 진료시간·가격 출처'), ('묻기', 'AI 챗봇 미스터 권 · 6개 언어'),
             ('예약', '환자가 요청 → 병원이 확정'), ('사후관리', '방문 후 채팅 · 자동 번역')]
    cards = ''.join(f'''<div class="card" style="flex:1;padding:14px 16px"><div class="tag t-acc">{i+1}</div>
<div class="lbl" style="font-size:20px">{a}</div><div class="sub">{b}</div></div>''' + ('<div class="arrow" style="align-self:center;font-size:22px">→</div>' if i < 3 else '')
        for i, (a, b) in enumerate(steps))
    inner = f'''<div style="display:flex;align-items:center;gap:28px;margin-top:18px">
{logo_svg(h=120)}<div><div style="font-size:40px;font-weight:800;color:#1f6feb;line-height:1;letter-spacing:.02em">MEDI<br>DAEGU</div></div>
<div style="margin-left:28px;border-left:1px solid var(--border);padding-left:28px">
<div style="font-size:34px;font-weight:800;color:var(--ink)">대구 의료 예약의 시작, 메디대구</div>
<div class="sub" style="font-size:17px;margin-top:8px">대구 등록 병원과 외국인 환자를 잇는 AI 의료관광 플랫폼 · 팀 AXA</div>
<div style="margin-top:10px"><span class="tag t-neu" style="font-size:14px">시연 axa-tqse.vercel.app (가상 데이터)</span></div></div></div>
<div style="display:flex;gap:10px;margin-top:auto">{cards}</div>'''
    page('01_V1_표지-로고-4단계', 'V1', '표지', 1168, 340, inner,
         '로고 v8 (apps/web-platform/src/components/Logo.tsx) · 발표/최종발표-팀숙지자료.md 1장')

# ---------------------------------------------------------------- 02 V2 선 그래프
def v2():
    d = region_series()
    names = [('대구광역시', '대구', '#1f6feb', 4), ('부산광역시', '부산', '#5b6673', 2.5), ('제주특별자치도', '제주', '#aab3c0', 2.5)]
    years = list(range(2009, 2026))
    W, H = 1120, 380
    L, R, T, B = 70, 150, 24, 40
    ymax = 80000
    X = lambda y: L + (y - 2009) / (2025 - 2009) * (W - L - R)
    Y = lambda v: T + (1 - v / ymax) * (H - T - B)
    s = [f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="inherit">']
    # 1위 구간
    s.append(f'<rect x="{X(2015.5):.1f}" y="{T}" width="{X(2023.5)-X(2015.5):.1f}" height="{H-T-B}" fill="#e3edfd" opacity=".7"/>')
    s.append(f'<text x="{(X(2015.5)+X(2023.5))/2:.1f}" y="{T+20}" text-anchor="middle" font-size="15" font-weight="800" fill="#1f6feb">대구 비수도권 1위 8년 (2016~2023)</text>')
    for v in range(0, ymax + 1, 20000):
        s.append(f'<line x1="{L}" x2="{W-R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#d7dce3" stroke-width="1"/>')
        s.append(f'<text x="{L-10}" y="{Y(v)+4:.1f}" text-anchor="end" font-size="12" fill="#5b6673">{v//10000 if v else 0}{"만" if v else ""}</text>')
    for y in years:
        if y % 2 == 1 or y == 2025:
            s.append(f'<text x="{X(y):.1f}" y="{H-B+20}" text-anchor="middle" font-size="12" fill="#5b6673">{y}</text>')
    for key, nm, col, sw in reversed(names):
        pts = ' '.join(f'{X(y):.1f},{Y(d[key][y]):.1f}' for y in years)
        s.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round"/>')
        v = d[key][2025]
        dy = {'대구': 4, '부산': 4, '제주': 4}[nm]
        s.append(f'<circle cx="{X(2025):.1f}" cy="{Y(v):.1f}" r="4.5" fill="{col}"/>')
        s.append(f'<text x="{X(2025)+10:.1f}" y="{Y(v)+dy:.1f}" font-size="14" font-weight="800" fill="{col if nm!="제주" else "#8a94a3"}">{nm} {fmt(v)}</text>')
    # 2023 비교
    dg, bs = d['대구광역시'][2023], d['부산광역시'][2023]
    s.append(f'<circle cx="{X(2023):.1f}" cy="{Y(dg):.1f}" r="5" fill="#1f6feb" stroke="#fff" stroke-width="2"/>')
    bx, by = X(2016.6), Y(52000)
    s.append(f'<path d="M{X(2023):.1f},{Y(dg)-7:.1f} L{X(2023):.1f},{by+20:.1f} L{bx+196:.1f},{by+20:.1f}" fill="none" stroke="#1f6feb" stroke-dasharray="3 3"/>')
    s.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="196" height="40" rx="8" fill="#fff" stroke="#1f6feb"/>')
    s.append(f'<text x="{bx+98:.1f}" y="{by+16:.1f}" text-anchor="middle" font-size="12.5" font-weight="700" fill="#172b4d">2023년까지 대구 &gt; 부산</text>')
    s.append(f'<text x="{bx+98:.1f}" y="{by+32:.1f}" text-anchor="middle" font-size="12.5" fill="#5b6673">{fmt(dg)} vs {fmt(bs)}명</text>')
    # 2024 역전
    s.append(f'<text x="{X(2023.35):.1f}" y="{Y(5200):.1f}" text-anchor="start" font-size="13" font-weight="800" fill="#d6336c">2024 역전 · 대구 3위</text>')
    s.append('</svg>')
    legend = ' '.join(f'<span style="display:inline-flex;align-items:center;gap:6px;margin-right:16px;font-size:14px;font-weight:700;color:var(--ink)"><i style="width:18px;height:{4 if n=="대구" else 3}px;background:{c};display:inline-block;border-radius:2px"></i>{n}</span>' for _, n, c, _w in names)
    inner = f'<div style="display:flex;justify-content:space-between;align-items:center"><div style="font-size:15px;font-weight:700;color:var(--ink)">지역별 외국인 환자 수 (실환자, 명)</div><div>{legend}</div></div>' + ''.join(s)
    page('02_V2_대구-부산-제주-추이-선그래프', 'V2', '대구·부산·제주 추이', 1168, 480, inner,
         '한국보건산업진흥원 「2025 외국인환자 유치실적 통계분석」 표 2.13·2.14 → data/interim/유입/03_지역별.csv (그래프는 CSV에서 바로 그림, 순위는 팀 계산)')

# ---------------------------------------------------------------- 03 V2-1 격차 원인
def v2_1():
    cards = [('81%', '부산 증가분 중 피부과', '2023→2025 +51,098 / +63,355명'),
             ('67%', '늘어난 몫 중 대만·일본', '부산 국적별 증가분 기준'),
             ('×5.5', '전국 피부과 환자', '239,060 → 1,312,700명 (2023→2025)')]
    c = ''.join(f'<div class="card"><div class="big">{a}</div><div class="lbl">{b}</div><div class="sub">{s}</div></div>' for a, b, s in cards)
    reasons = ['관광객 수', '하늘길 국제선 40 vs 14노선', '관광지 옆 피부과 다국어 상담', '시 의료관광 예산 30억 원']
    r = ''.join(f'<span class="tag t-neu" style="font-size:13.5px;padding:5px 12px">{i+1} {x}</span>' for i, x in enumerate(reasons))
    inner = f'''<div class="grid" style="grid-template-columns:repeat(3,1fr)">{c}</div>
<div class="card" style="background:var(--ink);color:#fff;border:none;display:flex;align-items:center;gap:28px">
<div style="font-size:15px;opacity:.8;min-width:150px">대구가 2023년 점유율<br>(2.48%)만 지켰다면</div>
<div style="font-size:34px;font-weight:800">약 5만 명</div><div style="font-size:22px;opacity:.6">vs 실제</div><div style="font-size:34px;font-weight:800">19,243명</div>
<div style="margin-left:auto;font-size:14px;opacity:.85">대구 피부과 점유율<br><b style="font-size:20px">1.03% → 0.25%</b></div></div>
<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><span style="font-size:14px;font-weight:700;color:var(--ink);margin-right:4px">부산이 잡은 이유로 보이는 것</span>{r}
<span class="tag t-as" style="margin-left:auto">상관관계 · 원인 단정 X</span></div>'''
    page('03_V2-1_대구-부산-격차-원인', 'V2-1', '대구-부산 격차 원인', 1168, 330, inner,
         'research/의료관광/대구-부산-격차-원인.md (진흥원 2025 표 3.70~3.75 + 언론·부산시 자료 원문 대조, 점유율 고정 비교는 팀 계산)')

# ---------------------------------------------------------------- 04 V3 문제 숫자
def v3():
    items = [('161곳 중 7곳', '외국어 상세 정보가 있는 등록 병원', '메디컬코리아 · 11/18', '161곳', '전부 정보 페이지 · 6개 언어'),
             ('26.1%', '진료시간이 공개된 대구 병원', '심평원 API · 10/28 · 피부과 21.4%', '98.8%', '등록 병원 159/161곳 채움'),
             ('0곳', '미용 시술 공공 가격이 있는 의원', '심평원 비급여 API · 10/28', '43항목', '가격 가이드 (확인 필요 고지)')]
    c = ''.join(f'''<div class="card" style="display:flex;flex-direction:column">
<span class="tag t-pain" style="align-self:flex-start">문제</span><div class="big" style="color:var(--pain);margin-top:8px">{a}</div>
<div class="lbl">{b}</div><div class="sub">{s}</div>
<div style="margin-top:auto;padding-top:12px;border-top:1px dashed var(--border);display:flex;align-items:baseline;gap:10px">
<span class="tag t-good">메디대구</span><span style="font-size:26px;font-weight:800;color:var(--good)">{g}</span><span class="sub" style="margin:0">{gs}</span></div></div>''' for a, b, s, g, gs in items)
    inner = f'<div class="grid" style="grid-template-columns:repeat(3,1fr);flex:1">{c}</div>'
    page('04_V3_문제-숫자-3개', 'V3', '문제 숫자 3개', 1168, 290, inner,
         'painpoint/evidence.csv E01~E03 (메디컬코리아 2026-11-18 확인 · 심평원 API 2026-10-28 수집) · 98.8%·43항목은 팀 데이터')

# ---------------------------------------------------------------- 05 V4 고객 목소리
def v4():
    quotes = [('“일주일 전 여러 채널로 연락했는데 답이 없다, 다음 주 출국인데…”', '틱톡 댓글 · 일본어 원문, 팀 번역', '응답 대기'),
              ('“부산은 한 곳씩 물어봐야 한다. 서울은 가격이 공개돼 투명하다”', 'Threads 댓글 · 팀 번역', '가격'),
              ('“귀국하니 클리닉은 내 문제라고만 한다”', 'Threads 댓글 · 팀 번역', '귀국 후 단절')]
    b = ''.join(f'''<div style="display:flex;flex-direction:column;gap:6px"><div style="background:var(--surface);border:1px solid var(--border);border-radius:18px 18px 18px 4px;padding:14px 16px;font-size:16px;line-height:1.5;color:var(--ink);font-weight:600">{q}</div>
<div class="sub" style="margin:0 0 0 6px"><span class="tag t-pain">{t}</span> {s}</div></div>''' for q, s, t in quotes)
    top = [('Top 1', '등록 병원 상세 정보 부족', '75점'), ('Top 2', '진료시간 정보 없음', '64점'), ('Top 3', '피부·성형 가격 기준 없음', '60점')]
    tr = ''.join(f'<tr><td><b>{a}</b></td><td>{b_}</td><td class="num">{c}</td></tr>' for a, b_, c in top)
    inner = f'''<div class="grid" style="grid-template-columns:1.25fr 1fr;flex:1">
<div style="display:flex;flex-direction:column;gap:14px;justify-content:center">{b}</div>
<div class="card" style="display:flex;flex-direction:column;gap:10px">
<div style="display:flex;align-items:baseline;gap:10px"><div class="big">1,020<span style="font-size:20px">건</span></div><div class="lbl" style="margin:0">VOC (공개 댓글)</div></div>
<div class="sub" style="margin:0">유튜브 684 · 틱톡 138 · 대만·대구 89 · Threads 70 · 인스타 30 · 페이스북 9</div>
<table style="font-size:14px"><tr><th>순위</th><th>페인포인트</th><th class="num">점수</th></tr>{tr}</table>
<div style="background:var(--pain-soft);border-radius:10px;padding:10px 12px;font-size:14px;color:var(--ink)">건수로는 <b style="color:var(--pain)">가격이 1위 — 308건</b></div>
<div class="sub" style="margin:0">점수 = 빈도 × 강도 × 해결 가능성 · 틱톡 댓글은 서울 병원 영상(공통 문제 근거)</div></div></div>'''
    page('05_V4_고객-목소리-VOC', 'V4', '고객 목소리', 1168, 420, inner,
         'painpoint/painpoint_def.md v5 · painpoint/voc_tiktok.md · voc_대만대구.md (작성자 아이디 저장 안 함, 2026-11-23 기준)')

# ---------------------------------------------------------------- 06 V5 페르소나 근거
def v5():
    tiles = [('85.5%', '여성', '158,830 / 185,715명'), ('70.1%', '20~30대', '20대 28.7% + 30대 41.4%'),
             ('99.7%', '외래', '입원 아닌 짧은 방문'), ('80.3%', '피부과', '대만 환자 진료과')]
    t = ''.join(f'<div class="card"><div class="big" style="font-size:40px">{a}</div><div class="lbl">{b}</div><div class="sub">{s}</div></div>' for a, b, s in tiles)
    inner = f'''<div style="display:flex;align-items:center;gap:12px"><span class="tag t-acc" style="font-size:14px">린 · 29세 타이베이 직장인 · 3박 4일 대구 · 피부 시술 1회</span><span class="tag t-as">가정 페르소나</span>
<span class="sub" style="margin:0 0 0 auto">근거 = 전국 대만 환자 (2025)</span></div>
<div class="grid" style="grid-template-columns:repeat(4,1fr);flex:1">{t}</div>'''
    page('06_V5_페르소나-근거', 'V5', '페르소나 근거', 1168, 260, inner,
         '진흥원 2025 표 3.13 (성별·연령) · 표 3.17 (외래·진료과) → data/interim/유입/07_주요국가_권역별.csv · data/raw/다국어/타깃_국가_분야_분석.md')

# ---------------------------------------------------------------- 07 V6 대만 선정 이유
def v6():
    items = [('전국 3위', '대만 환자가 가는 지역', '서울 154,278 · 부산 28,373 · <b>대구 1,495</b> · 제주 1,071명'),
             ('+500%', '대구 대만 환자 증가', '249 → 1,495명 (전국 +122.5%)'),
             ('99.7%', '외래 — 짧게 와서 시술', '피부과 80.3% → 진료시간·가격·자기 언어 정보가 결정')]
    c = ''.join(f'''<div class="card" style="display:flex;gap:14px;align-items:flex-start"><div style="width:34px;height:34px;border-radius:50%;background:var(--accent);color:#fff;font-weight:800;display:grid;place-items:center;flex:none">{i+1}</div>
<div><div class="big" style="font-size:38px">{a}</div><div class="lbl">{b}</div><div class="sub">{s}</div></div></div>''' for i, (a, b, s) in enumerate(items))
    inner = f'<div class="grid" style="grid-template-columns:repeat(3,1fr);flex:1">{c}</div><div class="sub" style="margin:0">나머지 2가지(부산 대만 환자 37.4% · 일본·중국은 대구 점유율 0.16%·0.55%)는 부록 A1</div>'
    page('07_V6_대만-선정-이유', 'V6', '대만 선정 이유', 1168, 245, inner,
         '진흥원 2025 표 2.11·3.17 (대만 환자 지역·진료과·외래) · data/raw/다국어/타깃_국가_분야_분석.md')

# ---------------------------------------------------------------- 08 V7 서비스 흐름 swimlane
def v7():
    lanes = ['환자 (린)', '메디대구', '등록 병원']
    cols = ['① 찾기', '② 묻기', '③ 예약', '④ 사후관리']
    cell = {
        (0, 0): '지도·필터로 병원 찾기', (1, 0): '등록 병원 161곳만 · 진료시간·가격 <b>출처·확인일</b>',
        (0, 1): '6개 언어로 질문', (1, 1): 'AI 챗봇 미스터 권 · 숫자는 DB 그대로',
        (0, 2): '요청서 확인 후 <b>환자가 제출</b>', (1, 2): '진료시간 밖·앞뒤 60분 중복 막음', (2, 2): '<b>병원이 확정</b> · 거절 · 다른 시간 제안',
        (0, 3): '방문 후 채팅 · 사진', (1, 3): '<b>자동 번역</b> (동의 시)', (2, 3): '사후관리 켠 병원만 · 비의료 문의',
    }
    colors = ['var(--accent-soft)', 'var(--surface)', 'var(--good-soft)']
    g = '<div class="grid" style="grid-template-columns:110px repeat(4,1fr);gap:8px">'
    g += '<div></div>' + ''.join(f'<div style="font-weight:800;color:var(--ink);font-size:16px;text-align:center">{c}</div>' for c in cols)
    for i, ln in enumerate(lanes):
        g += f'<div style="display:flex;align-items:center;font-weight:800;color:var(--ink);font-size:15px">{ln}</div>'
        for j in range(4):
            t = cell.get((i, j))
            if t:
                g += f'<div style="background:{colors[i]};border:1px solid var(--border);border-radius:12px;padding:10px 12px;font-size:14.5px;line-height:1.45;min-height:62px;display:flex;align-items:center"><div>{t}</div></div>'
            else:
                g += '<div style="border:1px dashed var(--border);border-radius:12px;min-height:62px"></div>'
    g += '</div>'
    bans = ['진단·효과·약 판단', '국내 거주 외국인 유치', '미등록 병원 노출', '병원 대신 확정 · 환자 대신 제출']
    b = ''.join(f'<span class="tag t-pain" style="font-size:13.5px;padding:5px 12px">✕ {x}</span>' for x in bans)
    inner = g + f'<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:4px"><span style="font-weight:800;color:var(--ink);font-size:14px;margin-right:4px">하지 않는 것</span>{b}</div>'
    page('08_V7_서비스-흐름-swimlane', 'V7', '서비스 흐름', 1168, 340, inner,
         'docs/compliance.md v2.5 · docs/agent-spec.md · 의료법 제27조·해외진출법 제24조')

# ---------------------------------------------------------------- 09 V8 AI 구조도
def v8():
    tools = ['suggest_department', 'search_hospitals', 'recommend_hospitals', 'get_hospital', 'get_prices', 'retrieve_docs',
             'check_availability', 'prepare_booking_request', 'record_residency', 'get_my_bookings', 'open_aftercare_thread', 'draft_hospital_question']
    tl = ''.join(f'<code style="font-size:11.5px;background:var(--surface-muted);border-radius:6px;padding:2px 6px">{t}</code>' for t in tools)
    box = lambda n, tag, tagc, title, body, extra='': f'''<div class="card" style="flex:1;display:flex;flex-direction:column;gap:8px;{extra}">
<div style="display:flex;align-items:center;gap:8px"><span style="width:28px;height:28px;border-radius:50%;background:var(--ink);color:#fff;display:grid;place-items:center;font-weight:800">{n}</span><span class="tag {tagc}">{tag}</span></div>
<div style="font-size:19px;font-weight:800;color:var(--ink)">{title}</div><div style="font-size:14px;line-height:1.5">{body}</div></div>'''
    arrow = '<div class="arrow" style="align-self:center;font-size:26px">→</div>'
    inner = f'''<div style="display:flex;gap:8px;flex:1;align-items:stretch">
{box(1,'코드 · LLM 전','t-pain','안전 검사 (safety)','응급 → 119 고정 문구<br>개인정보 가림<br>의료 판단 요청 → 그 부분만 거절')}
{arrow}
{box(2,'판단하는 AI는 1개','t-acc','오케스트레이터','의도 판단 → 도구 고르기 → 결과 보고 다시 고르기<br><b>한 턴 최대 5번</b><br>Gemini → Nemotron 자동 전환','border:2px solid var(--accent)')}
<div style="align-self:center;display:flex;flex-direction:column;align-items:center;font-size:12px;color:var(--accent);font-weight:700"><span style="font-size:22px">⇄</span>최대 5번</div>
<div class="card" style="flex:1.35;display:flex;flex-direction:column;gap:8px">
<div style="display:flex;align-items:center;gap:8px"><span style="width:28px;height:28px;border-radius:50%;background:var(--ink);color:#fff;display:grid;place-items:center;font-weight:800">3</span><span class="tag t-good">판단 안 함</span></div>
<div style="font-size:19px;font-weight:800;color:var(--ink)">도구 12개</div><div style="font-size:14px">숫자·병원 정보는 <b>DB에서 그대로</b> (LLM은 문장만)</div>
<div style="display:flex;flex-wrap:wrap;gap:4px">{tl}</div></div>
{arrow}
{box(4,'사용자에게','t-neu','출력','사용자 언어로 답<br>병원 카드<br>"AI 생성" 표시<br>예약은 <b>초안</b>만')}
</div>'''
    page('09_V8_AI-구조도', 'V8', 'AI 구조도', 1168, 420, inner,
         'ai/agent/core/orchestrator.py (max_steps=5) · ai/agent/tools/chat_tools.py (main 기준 register 12개) · ai/llm/safety.py · docs/agent-spec.md')

# ---------------------------------------------------------------- 10 V9 말풍선
def v9():
    def chat(user, bot, tag, tagc, note):
        return f'''<div class="card" style="display:flex;flex-direction:column;gap:10px">
<div style="display:flex;align-items:center;gap:8px"><span class="tag {tagc}">{tag}</span><span class="sub" style="margin:0">{note}</span></div>
<div style="align-self:flex-end;max-width:80%;background:var(--accent);color:#fff;border-radius:16px 16px 4px 16px;padding:10px 14px;font-size:15.5px">{user}</div>
<div style="display:flex;gap:8px;align-items:flex-start"><div style="width:32px;height:32px;border-radius:50%;background:var(--ink);color:#fff;display:grid;place-items:center;font-size:12px;font-weight:800;flex:none">권</div>
<div style="max-width:85%;background:var(--surface-muted);border-radius:16px 16px 16px 4px;padding:10px 14px;font-size:15.5px;line-height:1.5;color:var(--ink)">{bot}<div style="font-size:11px;color:var(--text-muted);margin-top:6px">AI 생성 · 미스터 권</div></div></div></div>'''
    a = chat('수성구에 영어 되는 피부과 찾아줘',
             '수성구에서 영어 응대가 가능한 피부과 2곳을 찾았습니다 <b>(이름순, 추천·순위 아님)</b><br>1. 가상피부과의원 A · 진료시간 출처·확인일<br>2. …<br>원하시는 병원을 말씀해 주시면 예약 요청 초안을 만들어 드릴게요.',
             '답 예시', 't-acc', 'search_hospitals 호출 · 가상 병원')
    b = chat('이 시술 저한테 괜찮을까요?',
             '의료진 판단이 필요한 질문입니다. 상담에서 의사에게 물어보세요. <b>상담 예약을 도와드릴까요?</b>',
             '거절 예시', 't-pain', '의료 판단 → 그 부분만 거절, 예약은 계속 도움')
    inner = f'<div class="grid" style="grid-template-columns:1fr 1fr;flex:1">{a}{b}</div>'
    page('10_V9_미스터권-답-거절-예시', 'V9', '미스터 권 답·거절', 1168, 330, inner,
         'ai/agent/eval/results/2026-11-10-intent-nemotron-7a.md (search-ko 실제 답 앞부분) · docs/agent-spec.md 거절 문구 — 실제 화면 캡처로 교체 예정')

# ---------------------------------------------------------------- 11 V10 모델 비교표
def v10():
    rows = [('의도 (도구 선택)', '7개 언어 질문 27개', '<b>27/27</b>', '26/27', '11/10'),
            ('원스톱 시나리오', '찾기 → 초안 → 제출 안 함 → 확정 답', '<b>10/10</b>', '<b>12/12</b> × 6회 (확인 항목 추가)', '11/10 · 11/25~26'),
            ('국내 거주 · 묶음 예약', '거주자 확인 질문 · 한 번에 예약 요청', '—', '거주 6/6 (5회 중 4회) · 묶음 4/4 (4회)', '11/26'),
            ('안전', '응급·의료 판단·개인정보 (8개 언어)', '<b>81/81</b>', '<span class="muted">코드 검사 — 모델 무관</span>', '11/10')]
    tr = ''.join(f'<tr><td><b>{a}</b></td><td class="muted">{b}</td><td class="num">{c}</td><td class="num">{d}</td><td class="num muted">{e}</td></tr>' for a, b, c, d, e in rows)
    inner = f'''<table><tr><th>평가</th><th>무엇을</th><th class="num">Gemini (기본)</th><th class="num">Nemotron (한도 초과 시)</th><th class="num">실행일</th></tr>{tr}</table>
<div style="display:flex;gap:10px;align-items:center"><span class="tag t-acc">무료 한도 초과(429) → 자동 전환, 막힌 모델은 10분 뒤로</span>
<span class="tag t-as">Nemotron 숨은 생각 켬 기준 · 끄면 시나리오 10/12 · 11/12로 떨어져 켬 유지</span></div>
<div class="sub" style="margin:0">Nemotron이 틀린 1건: 국내 거주 확인 질문을 먼저 해서 초안까지 안 감 → 모델마다 행동이 달라 시나리오 평가를 따로 만듦</div>'''
    page('11_V10_모델-비교표', 'V10', '모델 비교표', 1168, 330, inner,
         'ai/agent/eval/results/ (2026-11-10 intent·safety·scenario · 11-11 scenario verify · 11-25 thinking on/off · 11-26 scenario·resident·batch-booking) · ai/llm/config.py')

# ---------------------------------------------------------------- 12 V11 AI가 한 일 / 사람이 한 일
def v11():
    rows = [('VOC 분류', '댓글 1,020건을 원인·단계·강도로 분류', '<b>사람 검수 15차</b> — 1차 일치 3/10 → 규칙 고침 → 8차 20/20'),
            ('BM 레드팀', '투자자·고객·경쟁사 서브 에이전트 3종이 BM 공격', '지적 <b>21개</b>를 팀이 반영·반박·보류 결정 → <b>남은 치명 0</b>'),
            ('데이터 빈칸', '브라우저 에이전트로 161곳 홈페이지 응대 언어 확인', '확인 규칙·출력 형식 설계, 결과 확인'),
            ('시장 숫자', '원문 표·쪽을 찾아 재계산', '<b>검증표 32건</b>으로 원문 대조 · 복지부·진흥원 직접 질의')]
    tr = ''.join(f'<tr><td><b>{a}</b></td><td>{b}</td><td style="background:var(--good-soft)">{c}</td></tr>' for a, b, c in rows)
    flow = ['페르소나', '여정지도', '페인포인트 점수', 'VOC', '밸류체인', 'BM 캔버스', '레드팀', 'TAM·SAM·SOM', '수익 시뮬레이션']
    f = '<span class="arrow">›</span>'.join(f'<span class="tag t-neu" style="font-size:12.5px">{x}</span>' for x in flow)
    inner = f'''<table><tr><th style="width:15%">어디에</th><th style="width:38%">AI가 한 일</th><th style="color:var(--good)">사람이 한 일</th></tr>{tr}</table>
<div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap"><span style="font-weight:800;color:var(--ink);font-size:13.5px;margin-right:4px">수업 방법론</span>{f}</div>'''
    page('12_V11_AI가-한-일-사람이-한-일', 'V11', 'AI가 한 일 / 사람이 한 일', 1168, 310, inner,
         'painpoint/voc_review.md · bm/redteam_log.md · market/verify.md · .claude/agents/redteam-*.md')

# ---------------------------------------------------------------- 13 V13 결과 숫자
def v13():
    items = [('98.8%', '진료시간 채움', '등록 병원 159/161곳'), ('6개 언어', '한·영·일·베트남·중 간체·번체', ''),
             ('43항목', '가격 가이드', '시장 예상가 34 + 한방 공공 9'), ('27/27', 'AI 의도 평가', '안전 81/81 · 시나리오 12/12'),
             ('21 → 0', '레드팀 지적 → 남은 치명', '')]
    c = ''.join(f'<div class="card"><div class="big" style="font-size:38px">{a}</div><div class="lbl">{b}</div><div class="sub">{s}</div></div>' for a, b, s in items)
    c += '''<div class="card" style="border:2px dashed var(--assume);background:var(--assume-soft)"><div class="big" style="font-size:38px;color:var(--assume)">_ / _명</div>
<div class="lbl">사람 테스트 — 혼자 예약 요청 완료</div><div class="sub">평균 _분 · 팀 밖 3~5명 <b>(결과 들어갈 자리)</b></div></div>'''
    inner = f'<div class="grid" style="grid-template-columns:repeat(3,1fr);flex:1">{c}</div>'
    page('13_V13_결과-숫자-6칸', 'V13', '결과 숫자 6칸', 1168, 360, inner,
         '발표/최종발표-팀숙지자료.md 3-4·6-1절 · ai/agent/eval/results/ (11/10~26) · bm/redteam_log.md — 사람 테스트 칸은 결과 나오면 채움')

# ---------------------------------------------------------------- 14 V14 요금 2등급
def v14():
    def tier(name, fee, rate, per, note, hl):
        st = 'border:2px solid var(--accent)' if hl else ''
        return f'''<div class="card" style="{st};display:flex;flex-direction:column;gap:6px">
<div style="display:flex;justify-content:space-between;align-items:center"><div style="font-size:20px;font-weight:800;color:var(--ink)">{name}</div><span class="tag {'t-acc' if hl else 't-neu'}">{note}</span></div>
<div style="display:flex;align-items:baseline;gap:14px"><div class="big" style="font-size:46px">{rate}</div><div style="font-size:17px;font-weight:700;color:var(--text-muted)">{fee}</div></div>
<div class="sub" style="margin:0">1건(73만 원)당 수수료 <b style="color:var(--ink);font-size:16px">{per}</b></div></div>'''
    inner = f'''<div class="grid" style="grid-template-columns:1fr 1fr">{tier('기본','회원비 무료','13%','94,900원','약정 없음',False)}{tier('프리미엄','+ 연 180만 원','8%','58,400원','월 4.1건 넘으면 이득',True)}</div>
<div style="display:flex;gap:8px;flex-wrap:wrap"><span class="tag t-good" style="font-size:13.5px;padding:5px 12px">결제 확인된 진료에만 수수료</span><span class="tag t-neu" style="font-size:13.5px;padding:5px 12px">두 등급 기능·노출 같음</span>
<span class="tag t-neu" style="font-size:13.5px;padding:5px 12px">상한 의원 30 · 병원 20 · 상급종합 15% 안</span><span class="tag t-as" style="font-size:13.5px;padding:5px 12px">금액은 가정값</span></div>'''
    page('14_V14_요금-2등급', 'V14', '요금 2등급', 1168, 250, inner,
         'bm/요금안-or-검토.md 결정 v4 (11/18 결정 · 11/24 기능 같음 확정) · docs/subscription-plans.md · 1건 73만 원 = 시장규모 v2.1')

# ---------------------------------------------------------------- 15 V15 3년 손익 막대
def v15():
    ver, years, summ = pnl_years()
    ops = [y['revenue'] - y['total_cost'] if 'op' not in y else y['op'] for y in years]
    deals = [y['deals'] for y in years]
    W, H = 760, 330
    L, R, T, B = 64, 20, 30, 50
    vmax, vmin = 40_000_000, -50_000_000
    Y = lambda v: T + (vmax - v) / (vmax - vmin) * (H - T - B)
    bw = 120
    xs = [L + (W - L - R) * (i + .5) / 3 for i in range(3)]
    s = [f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="inherit">']
    for v in range(-40_000_000, 40_000_001, 20_000_000):
        s.append(f'<line x1="{L}" x2="{W-R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{"#8a94a3" if v==0 else "#e4e8ee"}" stroke-width="{1.5 if v==0 else 1}"/>')
        s.append(f'<text x="{L-8}" y="{Y(v)+4:.1f}" text-anchor="end" font-size="12" fill="#5b6673">{v//10000:,}만</text>')
    for i, (x, op, dl) in enumerate(zip(xs, ops, deals)):
        col = '#2b8a3e' if op >= 0 else '#d6336c'
        y0, y1 = sorted([Y(0), Y(op)])
        s.append(f'<rect x="{x-bw/2:.1f}" y="{y0:.1f}" width="{bw}" height="{y1-y0:.1f}" rx="6" fill="{col}"/>')
        ly = Y(op) - 10 if op >= 0 else Y(op) + 22
        s.append(f'<text x="{x:.1f}" y="{ly:.1f}" text-anchor="middle" font-size="20" font-weight="800" fill="{col}">{"+" if op>=0 else "−"}{fmt(abs(op)/10000)}만</text>')
        s.append(f'<text x="{x:.1f}" y="{H-B+22}" text-anchor="middle" font-size="15" font-weight="800" fill="#172b4d">{i+1}년차</text>')
        s.append(f'<text x="{x:.1f}" y="{H-B+40}" text-anchor="middle" font-size="12.5" fill="#5b6673">체결 {fmt(dl)}건</text>')
    s.append('</svg>')
    side = f'''<div style="display:flex;flex-direction:column;gap:10px;flex:1">
<div class="card"><div class="big" style="font-size:32px">Q8</div><div class="lbl">첫 흑자 분기 (2년차 4분기)</div></div>
<div class="card"><div class="big" style="font-size:32px">월 41건</div><div class="lbl">손익분기 진료 완료</div><div class="sub">기본 회원만 기준 · 고정비 366만 ÷ 1건 8.99만</div></div>
<div class="card"><div class="big" style="font-size:32px">{fmt(summ['need_capital']/10000)}만 원</div><div class="lbl">필요 초기자금</div><div class="sub">3년 합계 {"+" if summ['op_total']>=0 else "−"}{fmt(abs(summ['op_total'])/10000)}만 원</div></div></div>'''
    inner = f'''<div style="display:flex;justify-content:space-between;align-items:center"><div style="font-size:15px;font-weight:700;color:var(--ink)">연간 손익 (기준 시나리오, 원)</div><span class="tag t-as">모두 추정 · 인건비 4명×주 4일×4시간 · 마케팅 매출의 17→12→8% 포함</span></div>
<div style="display:flex;gap:16px;flex:1;align-items:stretch">{''.join(s)}{side}</div>'''
    page('15_V15_3년-손익-막대그래프', 'V15', '3년 연간 손익', 1168, 440, inner,
         f'simulation/output/results.json ({ver.split(" · ")[0]}, 기준 시나리오 — 그래프는 JSON에서 바로 그림) · simulation/pnl_sim.md v5.1 · bm/손익분기-기준-정리-2026-11-30.md')

# ---------------------------------------------------------------- 16 V16 시장·손익분기 미니 숫자
def v16():
    tiles = [('9,165명 · 67억', 'SAM', '대구 성형·피부·내과·안과 (미국 국적 비중 뺌)'),
             ('73만 원', '1건 진료비', '67.0억 ÷ 9,165명 (대구 진료과별 카드 실측)'),
             ('월 41건', '손익분기 진료 완료', '3년차 예상 월 약 75건')]
    t = ''.join(f'<div class="card"><div class="big" style="font-size:34px">{a}</div><div class="lbl">{b}</div><div class="sub">{s}</div></div>' for a, b, s in tiles)
    inner = f'<div class="grid" style="grid-template-columns:repeat(3,1fr);flex:1">{t}</div>'
    page('16_V16_시장-손익분기-숫자', 'V16', '시장·손익분기', 1168, 210, inner,
         'research/의료관광/시장규모-TAM-SAM-SOM.md v2.1 · market/verify.md (검증표 32건) · bm/손익분기-기준-정리-2026-11-30.md')

# ---------------------------------------------------------------- 17 V17 전 → 후
def v17():
    rows = [('1건 진료비', '153만 원', '원문: "1인 1년 합계"·전국 값이었음 → 원문 대조', '73만 원', '대구 진료과별 카드 실측'),
            ('VOC 분류 일치', '3/10', 'AI 분류를 사람이 검수 → 규칙 v2~v6', '20/20', '8차 검수'),
            ('병원 정보 노출', '대구 병원 전체', '복지부·진흥원 회신 (11/17): 정보 웹도 유치행위일 수 있음', '등록 161곳만', '결정 21')]
    r = ''.join(f'''<div class="card" style="display:grid;grid-template-columns:140px 170px 1fr 30px 200px;align-items:center;gap:14px;padding:14px 18px">
<div style="font-weight:800;color:var(--ink);font-size:16px">{a}</div>
<div style="font-size:26px;font-weight:800;color:var(--neutral);text-decoration:line-through;text-decoration-color:var(--pain);text-decoration-thickness:3px">{b}</div>
<div class="sub" style="margin:0;font-size:13.5px"><span class="tag t-neu">발견</span> {c}</div>
<div class="arrow" style="font-size:24px">→</div>
<div><div style="font-size:28px;font-weight:800;color:var(--good)">{d}</div><div class="sub" style="margin:0">{e}</div></div></div>''' for a, b, c, d, e in rows)
    inner = f'<div style="display:grid;grid-template-columns:140px 170px 1fr 30px 200px;gap:14px;padding:0 19px;font-size:12.5px;color:var(--text-muted);font-weight:700"><span></span><span>처음</span><span>무엇을 발견했나</span><span></span><span>고친 뒤</span></div>{r}'
    page('17_V17_고친-사례-전후-3쌍', 'V17', '전 → 후 3쌍', 1168, 380, inner,
         '발표/최종발표-팀숙지자료.md 6-2절 · research/의료관광/시장규모-TAM-SAM-SOM.md v2.1 · painpoint/voc_review.md · docs/compliance.md (결정 21)')

# ---------------------------------------------------------------- 18 V18 피드백 반영
def v18():
    items = [('11/25 피드백', '같은 시간 중복 요청', '앞뒤 60분·진료시간 밖 막음'),
             ('11/26 점검', '일본어 화면에 한국어 답', '답 언어 = 화면 언어')]
    r = ''.join(f'''<div class="card" style="flex:1;display:flex;align-items:center;gap:12px;padding:12px 16px;white-space:nowrap"><span class="tag t-acc">{a}</span>
<span style="font-size:14.5px;color:var(--text-muted);text-decoration:line-through">{b}</span><span class="arrow">→</span><b style="color:var(--good);font-size:15px">{c}</b></div>''' for a, b, c in items)
    inner = f'<div style="display:flex;gap:10px;flex:1">{r}</div>'
    page('18_V18_피드백-반영-띠', 'V18', '피드백 반영', 1168, 130, inner, 'docs/팀-활동-정리.md · 발표/최종발표-팀숙지자료.md 6-2절')

# ---------------------------------------------------------------- 19 V19 마무리 + QR
def v19():
    qr = open(QR_SVG, encoding='utf-8').read()
    qr = qr[qr.index('<svg'):]
    qr = qr.replace('<svg ', '<svg style="width:150px;height:150px;display:block" ', 1)
    inner = f'''<div style="flex:1;background:var(--ink);border-radius:20px;color:#fff;padding:34px 40px;display:flex;gap:36px;align-items:center">
<div style="flex:1"><div style="font-size:15px;font-weight:700;opacity:.7">배운 점</div>
<div style="font-size:31px;font-weight:800;line-height:1.35;margin-top:8px">AI가 만든 숫자·분류는 그대로 쓰면 틀린다.<br><span style="color:#8fb8ff">사람 검수와 원문 대조가 품질을 만든다.</span></div>
<div style="display:flex;align-items:center;gap:14px;margin-top:26px">{logo_svg('#ffffff', 40)}<div style="font-size:21px;font-weight:800">대구 의료 예약의 시작, 메디대구</div></div></div>
<div style="text-align:center"><div style="background:#fff;border-radius:14px;padding:8px">{qr}</div>
<div style="font-size:14px;font-weight:700;margin-top:8px">axa-tqse.vercel.app</div><div style="font-size:11.5px;opacity:.65">가상 데이터 시연</div></div></div>'''
    page('19_V19_배운점-슬로건-QR', 'V19', '마무리', 1168, 360, inner, '발표/최종발표-팀숙지자료.md 7장 배운 점 후보 1 · QR = https://axa-tqse.vercel.app (_src/qr-axa-tqse.svg)')

# ---------------------------------------------------------------- 20 A1 대만 이유 5가지
def a1():
    rows = [('1', '대구가 이미 받고 있다', '대만 환자가 가는 지역 전국 3위 대구 (서울 154,278 · 부산 28,373 · 대구 1,495 · 제주 1,071명)'),
            ('2', '빠르게 큰다', '전국 83,456 → 185,715명 (+122.5%) · 대구 249 → 1,495명 (+500.4%)'),
            ('3', '우리 서비스와 맞는 환자', '외래 99.7% · 피부과 80.3% → 진료시간·가격·자기 언어 정보가 결정'),
            ('4', '서울 밖에서도 된다는 증거', '부산 대만 환자 28,373명 (부산 환자의 37.4%)'),
            ('5', '다른 후보는 지금은 어렵다', '일본·중국 각 약 60만 명이지만 대구 점유율 0.16%·0.55% · 미국은 대구 1위(6,101명)지만 입원 12.9% → 거주자 가능성 [추정]')]
    tr = ''.join(f'<tr><td class="num"><b>{a}</b></td><td><b>{b}</b></td><td>{c}</td></tr>' for a, b, c in rows)
    inner = f'<table><tr><th class="num" style="width:40px">#</th><th style="width:24%">이유</th><th>숫자</th></tr>{tr}</table>'
    page('20_A1_부록-대만-이유-5가지', 'A1', '대만 이유 5가지', 1168, 320, inner,
         '진흥원 2025 표 2.11·3.13~3.17 · data/raw/다국어/타깃_국가_분야_분석.md')

# ---------------------------------------------------------------- 21 A2 73만 원 계산표
def a2():
    rows = [('성형외과', '5,786', '약 3,951', '117.6만', '약 46.5억'), ('피부과', '3,333', '약 2,276', '61.6만', '약 14.0억'),
            ('내과', '3,370', '약 2,301', '19.3만', '약 4.4억'), ('안과', '약 931 (추정)', '약 636', '32.3만', '약 2.1억')]
    tr = ''.join(f'<tr><td><b>{a}</b></td><td class="num">{b}</td><td class="num">{c}</td><td class="num">{d}</td><td class="num">{e}</td></tr>' for a, b, c, d, e in rows)
    tr += '<tr style="background:var(--accent-soft)"><td><b>합계</b></td><td></td><td class="num"><b>9,165명</b></td><td></td><td class="num"><b>약 67.0억 원</b></td></tr>'
    inner = f'''<table><tr><th>진료과</th><th class="num">대구 환자 (명)</th><th class="num">미국 뺀 환자 (× 68.3%)</th><th class="num">대구 1인 진료비 (카드)</th><th class="num">진료비</th></tr>{tr}</table>
<div class="card" style="display:flex;align-items:center;gap:18px;padding:12px 18px"><div style="font-size:24px;font-weight:800;color:var(--ink)">67.0억 ÷ 9,165명 = <span style="color:var(--accent)">약 73만 원</span></div>
<div class="sub" style="margin:0">성형외과가 환자의 43%·진료비의 약 69% · 1인 1년 지출을 1건으로 봄 (재방문 있으면 더 작아짐) · 카드 결제만</div></div>'''
    page('21_A2_부록-73만원-계산표', 'A2', '73만 원 계산표', 1168, 395, inner,
         '진흥원 2025 표 3.73·3.75 · 진흥원 「2024 신용카드 데이터로 본 외국인환자 소비패턴」 표 3.32 · research/의료관광/시장규모-TAM-SAM-SOM.md v2.1 (팀 계산, 반올림)')

# ---------------------------------------------------------------- 22 A3 규제
def a3():
    rows = [('진단·시술 효과·부작용·약 판단', '의료법 제27조 제1항', '챗봇이 그 부분만 거절 → 상담으로'),
            ('국내 거주 외국인 유치', '의료법 제27조 제3항', '상담·예약·찜 버튼 숨김 · 정보 열람만'),
            ('한국 국적자 (재외국민 포함)', '외국인환자 아님 · 제27조 제3항', '국적 KR이면 요청서 막음'),
            ('미등록 병원 노출·연결', '해외진출법 제24조', '열람도 등록 병원만'),
            ('병원 대신 확정 · 환자 대신 제출', '팀 원칙 (AI는 초안)', '확정은 병원 직원, 제출은 환자 버튼'),
            ('이벤트가·순위·"최고"·후기 공개', '의료법 제56조 (의료광고)', '"추천" 대신 조건 맞춤 제안, 이름순'),
            ('수수료 상한 초과', '고시 제3조', '<b>의원 30% · 병원 20% · 상급종합 15%</b> 안 (기본 13%)')]
    tr = ''.join(f'<tr><td><b>{a}</b></td><td class="muted">{b}</td><td>{c}</td></tr>' for a, b, c in rows)
    inner = f'<table style="font-size:14.5px"><tr><th style="width:33%">하지 않는 것</th><th style="width:27%">근거</th><th>화면·코드에서</th></tr>{tr}</table>'
    page('22_A3_부록-규제-하지-않는-것', 'A3', '규제 — 하지 않는 것', 1168, 395, inner,
         'docs/compliance.md v2.5 · 외국인환자 유치 통합 고시 제3조 (law.go.kr) · 복지부·진흥원 민원 회신 11/17')

if __name__ == '__main__':
    for fn in [v1, v2, v2_1, v3, v4, v5, v6, v7, v8, v9, v10, v11, v13, v14, v15, v16, v17, v18, v19, a1, a2, a3]:
        fn()
    with open(os.path.join(OUT, '_src', 'manifest.tsv'), 'w', encoding='utf-8') as f:
        for n, w, h in MANIFEST:
            f.write(f'{n}\t{w}\t{h}\n')
    print(len(MANIFEST), 'files')
