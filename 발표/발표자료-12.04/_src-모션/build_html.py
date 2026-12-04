import json, base64, html, math, re, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1]
deck = json.load(open(os.path.join(HERE, "deck.txt"), encoding="utf-8"))
pages = deck["design_content"]["pages"]


def b64(name, mime):
    return f"data:{mime};base64," + base64.b64encode(open(os.path.join(HERE, "assets", name), "rb").read()).decode()


MEDIA = {
    "MAHcp9rFx7o": b64("kwon_left.webp", "image/webp"),
    "MAHcjKtK7Xk": b64("dcard.webp", "image/webp"),
    "MAHcjOVNde8": b64("insta.webp", "image/webp"),
    "MAHceROOo50": b64("lin.webp", "image/webp"),
    "MAHcoy2YQCg": b64("kwon_bottom.webp", "image/webp"),
    "MAHconX_CM0": b64("kwon_end.webp", "image/webp"),
    "VAHco_HTQlg": b64("run.gif", "image/gif"),
}
KWON = {"LB9cm7FhQNQ6fWzG": "peek-x", "LB7C4hTHkzFnPTJ2": "peek-y", "LBtgM5FXYTSgzFFH": "peek-y"}
LOGO_IDS = {"LBBR34v2mvLmggVm", "LB7tVsT5ZmLpz3Xn"}
RUNNER_ID = "LBb2Htb0GZ3bfmBK"

LOGO_SVG = """<svg class="logo" viewBox="319 251 886 336" width="100%" height="100%">
<g transform="translate(330 260) scale(1.15)" fill="none" stroke="#1e6dea" stroke-width="24" stroke-linejoin="round">
<path d="M24 228 V24 L96 108 L168 24 V204"/>
<path d="M168 24 H210.0 A102 102 0 0 1 210.0 228 H192"/>
<circle cx="168" cy="228" r="24"/>
</g>
<text x="986" y="440" text-anchor="middle" font-size="150" font-weight="600" fill="#1e6dea" letter-spacing="22" font-family="Segoe UI, Pretendard Variable, sans-serif">MEDI</text>
<text x="990" y="520" text-anchor="middle" font-size="46" font-weight="500" fill="#5b8ff0" letter-spacing="30" font-family="Segoe UI, Pretendard Variable, sans-serif">DAEGU</text>
</svg>"""

# ㄹ timeline path (page 4) in slide coordinates
TL_SEGS = [1436, math.pi * 115, 1440, math.pi * 115, 1320]
TL_TOTAL = sum(TL_SEGS)
TL_PATH = "M244 395 H1680 A115 115 0 0 1 1680 625 H240 A115 115 0 0 0 240 855 H1560"


def tl_s(cx, cy):
    if cy < 560:
        d = max(0, cx - 244)
    elif cy < 800:
        d = TL_SEGS[0] + TL_SEGS[1] + max(0, 1680 - cx)
    else:
        d = sum(TL_SEGS[:4]) + max(0, cx - 240)
    return min(1, d / TL_TOTAL)


def esc(s):
    return html.escape(s, quote=True)


def fmt(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def color_of(fill):
    if fill and fill.get("color") and fill["color"].get("color"):
        return fill["color"]["color"]
    return None


def plain(e):
    return "".join(r["characters"] for r in e.get("textRegions", []))


def maxfs(e):
    return max((r["formatting"]["fontSize"] for r in e.get("textRegions", [])), default=0)


RECT_RE = re.compile(r"^M0 0 H([\d.]+) V([\d.]+) H0 Z$")
NUM_RE = re.compile(r"\d")


def base_delay(top, left):
    return 0.12 + max(0, top - 100) / 900 * 1.1 + left / 1920 * 0.3


class Ctx:
    def __init__(self, pi, page):
        self.pi = pi
        self.page = page


def anim_for(ctx, e, top, left, w, h):
    """returns (anim_class or None, delay, extra_classes, extra_attrs)"""
    pi, t = ctx.pi, e["type"]
    eid = e["id"]
    extra, attrs = [], {}
    if eid in KWON:
        return None, 0, [], {"style-delay": {1: "0.6", 10: "1.55", 24: "0.9"}[pi]}
    if eid in LOGO_IDS:
        return None, 0, [], {}
    if pi in (0, 1):
        return None, 0, [], {}
    # persistent header timeline: static, except the current-step ring pulses
    if top < 100:
        if t == "shape" and abs(w - 30) < 1 and abs(top - 33) < 1:
            extra.append("pulse")
        return None, 0, extra, attrs
    d = base_delay(top, left)
    a = "a-up"
    if t == "text" and top >= 990:
        return "a-fade", 1.6, extra, attrs
    if t == "shape" and w * h > 250000:
        a = "a-zoom"
    if t == "text" and maxfs(e) >= 40 and top >= 380 and NUM_RE.search(plain(e)) and pi in (5, 20, 21):
        attrs["data-count"] = "1"

    # ---- page specific choreography ----
    if pi == "pos":  # 포지셔닝 맵 (12/4 추가, 무엇을 만들었나 다음)
        k, i = eid[:3], int(eid[3:])
        if k == "POS":
            if i == 10: return "a-zoom", 0.3, extra, attrs
            if i == 11: return "a-pop", 2.0, extra, attrs
            if i in (12, 13): return "a-fade", 0.6, extra, attrs
            if i == 14: return "a-growx", 0.6, extra, attrs
            if i in (15, 16, 17): return "a-fade", 0.8, extra, attrs
            if 18 <= i <= 22: return "a-pop", 1.1 + (i - 18) * 0.15, extra, attrs
            if i == 23: return "a-pop", 2.4, extra + ["pulse"], attrs
            if i == 24: return "a-pop", 2.45, extra, attrs
            if 25 <= i <= 30: return "a-right", 2.9 + (i - 25) // 2 * 0.3, extra, attrs
        else:
            if 11 <= i <= 17: return "a-fade", 0.9, extra, attrs
            if i == 18: return "a-fade", 2.2, extra, attrs
            if 19 <= i <= 23: return "a-fade", 1.15 + (i - 19) * 0.15, extra, attrs
            if i in (24, 25): return "a-up", 2.55, extra, attrs
            if 26 <= i <= 31: return "a-right", 3.0 + (i - 26) // 2 * 0.3, extra, attrs
    elif pi == 1:
        if t == "text":
            d = {224: 2.0, 289: 2.25}.get(round(top), 3.2)
    elif pi == 3:
        if t == "shape" and h <= 8:
            a, d = "a-growx", 0.35 + (top - 350) / 175 * 0.18
        elif left >= 760:
            a = "a-right"
            d = 0.3 + (top - 240) / 175 * 0.18 + (left - 760) / 460 * 0.12
    elif pi == 4:
        if t == "shape" and color_of(e["paths"][0].get("fill")) == "#d5dbe3":
            return "a-fade", 0.1, ["track"], attrs
        if eid == RUNNER_ID:
            return None, 0, ["runner"], attrs
        if 340 < top < 1000:
            cx, cy = left + w / 2, top + h / 2
            if t == "text" and top > 400:  # labels sit under their dot
                cy = top - 20 if top < 560 else (top - 20)
            attrs["data-s"] = fmt(tl_s(cx, cy))
            return None, 0, ["ms"], attrs
    elif pi == 5:
        if t == "shape" and abs(w - 800) < 1 and abs(h - 400) < 1:
            col = e["paths"][0]["stroke"]["color"]["color"]
            d = {"#a9b1bc": 0.6, "#4b5563": 0.8, "#1e6dea": 1.2}.get(col, 0.6)
            return "a-draw", d, ["chartline"], attrs
        if t == "shape" and w <= 16:
            return "a-pop", 2.6, extra, attrs
        if 1000 <= left <= 1180 and top > 470:
            return "a-left", 2.7, extra, attrs
        if left >= 1220 and top > 460:
            d = 3.0 + (left - 1231) / 600 * 0.4 + (top - 470) / 400 * 0.4
            a = "a-pop" if t == "text" and maxfs(e) > 60 else "a-up"
    elif pi == 6:
        if t == "line":
            a, d = "a-growy", 1.0
    elif pi == 7:
        if t == "shape" and w > 2000:
            a, d = "a-sweep", 0.25 if top < 600 else 1.9
        elif t == "rect":
            a = "a-pop"
        elif t == "text" and round(top) == 501:
            attrs["data-type"] = "1"
            d = 0.9 if left < 900 else 1.4
        elif top >= 760 and top < 900:
            d = 2.1 + left / 1920 * 0.5
    elif pi == 8:
        if t == "rect":
            return "a-right", 0.3, ["float"], attrs
    elif pi == 9:
        if t == "text" and plain(e) == "→":
            return "a-pop", 1.2, ["nudge"], attrs
        if left >= 1000:
            a, d = "a-right", 1.3 + (top - 460) / 400 * 0.6
        elif top >= 450:
            a, d = "a-left", 0.4 + (top - 460) / 400 * 0.6
    elif pi == 10:
        if eid in KWON:
            return None, 0, [], {"style-delay": "1.55"}
        if 400 <= top < 830:
            col = 0 if left < 340 else min(3, int((left - 360) // 360))
            if left < 340:
                d = 0.3 + (top - 400) / 400 * 0.4
                a = "a-left"
            else:
                d = 0.5 + col * 0.42 + (top - 400) / 400 * 0.3
        elif top >= 830:
            a, d = "a-pop", 2.5 + left / 1920 * 0.6
    elif pi == 11:
        if top >= 460 and top < 760:
            i = max(0, min(4, round((left - 128) / 342)))
            d = 0.35 + i * 0.3 + (0.1 if t == "text" else 0)
            if t == "shape" and w > 200:
                extra.append("glow")
                attrs["style-bi"] = str(i)
        elif top >= 780:
            d = 2.0
    elif pi == 12:
        if t == "shape" and abs(w - 30) < 1 and color_of(e["paths"][0].get("fill")) == "#e8590c":
            ctx.badge = getattr(ctx, "badge", 0) + 1
            return "a-pop", 2.2 + ctx.badge * 0.32, extra, attrs
        if t == "text" and abs(w - 30) < 1 and plain(e).isdigit():
            return "a-pop", 2.2 + int(plain(e)) * 0.32 + 0.05, extra, attrs
        if top > 280 and top < 990:
            d = 0.25 + (top - 280) / 700 * 1.5 + left / 1920 * 0.25
            if t == "shape" and w <= 30:
                a = "a-fade"
    elif pi in (15, 16, 17, 18, 19):
        if 280 <= top < 860:
            if left < 860:
                a, d = "a-left", 0.35 + (top - 288) / 500 * 0.5
            elif left < 930:
                return "a-fade", 1.0, extra, attrs  # 개선 5장 화살표는 움직이지 않음 (12/4)
            else:
                d = 1.2 + max(0, top - 288) / 450 * 1.2 + (left - 932) / 860 * 0.1
                a = "a-right" if top < 440 else "a-up"
        elif top >= 860 and top < 990:
            a, d = "a-up", 2.75
    elif pi == 20:
        if top >= 430:
            row = 0 if top < 670 else 1
            colx = 0 if left < 690 else (1 if left < 1260 else 2)
            d = 0.4 + (row * 3 + colx) * 0.18 + (0.08 if t == "text" else 0)
            a = "a-pop" if t == "shape" else "a-up"
    elif pi == 21:
        if t == "shape" and left >= 800 and h > 40 and w < 300:
            if top >= 640:
                return "a-growdown", 1.1 if left < 1000 else 1.5, extra, attrs
            return "a-growup", 1.9, extra, attrs
        if t == "shape" and w > 1000 and top > 600 and top < 700:
            return "a-growx", 0.8, extra, attrs
        if left >= 740 and 400 < top < 900:
            lbl = {817: 1.4, 1113: 1.8, 1458: 2.2, 767: 1.4}
            if top > 430:
                d = 1.4 if left < 1000 else (1.8 if left < 1400 else 2.2)
                a = "a-fade" if not attrs.get("data-count") else "a-up"
            else:
                d = 0.7
        elif left < 700 and top > 500:
            a, d = "a-left", 0.35 + (top - 520) / 330 * 0.5
        elif left < 700 and 380 < top <= 500:  # 1건 진료비 153만 → 73만 정정 (요금 카드 위)
            a, d = "a-left", 0.15 + (top - 410) / 52 * 0.1
        elif top >= 890:
            a, d = "a-up", 2.6
    elif pi == 22:
        if top >= 640 and top < 990:
            d = 1.0 + left / 1920 * 1.0 + (top - 640) / 300 * 0.2
    elif pi == 23:
        if top >= 780 and top < 990:
            d = 1.7
    elif pi == 24:
        if eid in KWON:
            return None, 0, [], {"style-delay": "0.9"}
        if t == "text":
            d = {390: 0.3, 460: 0.5}.get(round(top), 1.6)
            if round(top) == 640:
                a = "a-pop"
    return a, d, extra, attrs


def wrap(e, top, left, w, h, inner, ctx, rel=(0, 0), tag_extra="", force_cls=""):
    a, d, extra, attrs = anim_for(ctx, e, top, left, w, h)
    cls = ["el", "k-" + e["type"]] + extra + (["anim", a] if a else []) + ([force_cls] if force_cls else [])
    st = f"left:{fmt(left - rel[1])}px;top:{fmt(top - rel[0])}px;width:{fmt(w)}px;height:{fmt(h)}px;"
    if e.get("opacity", 1) != 1:
        st += f"opacity:{e['opacity']};"
    if a:
        st += f"--d:{d:.2f}s;"
    if "style-bi" in attrs:
        st += f"--bi:{attrs.pop('style-bi')};"
    if "style-delay" in attrs:
        st += f"--pd:{attrs.pop('style-delay')}s;"
    at = "".join(f' {k}="{esc(v)}"' for k, v in attrs.items())
    return f'<div id="e-{e["id"]}" class="{" ".join(cls)}" style="{st}"{at}{tag_extra}>{inner}</div>'


def render(e, ctx, rel=(0, 0)):
    t = e["type"]
    top, left, w, h = e["top"], e["left"], e["width"], e["height"]
    if t == "text":
        spans = []
        single = "\n" not in plain(e)
        for r in e["textRegions"]:
            f = r["formatting"]
            s = (f"font-size:{fmt(f['fontSize'])}px;font-weight:{700 if f['fontWeight'] == 'bold' else 400};"
                 f"color:{f['color']};")
            if f.get("fontStyle") == "italic":
                s += "font-style:italic;"
            if f.get("decoration") == "underline":
                s += "text-decoration:underline;"
            spans.append(f'<span style="{s}">{esc(r["characters"])}</span>')
        f0 = e["textRegions"][0]["formatting"]
        lh = f0.get("lineHeight", 1.4)
        st = f"text-align:{ {'start': 'left', 'end': 'right'}.get(f0['textAlign'], f0['textAlign']) };line-height:{lh};"
        if single and h <= maxfs(e) * lh * 1.35:
            st += "white-space:nowrap;"
        inner = f'<div class="tx" style="{st}">{"".join(spans)}</div>'
        return wrap(e, top, left, w, h, inner, ctx, rel)
    if t == "shape":
        vb = e["viewBox"]
        p0 = e["paths"][0]
        m = RECT_RE.match(p0["d"]) if len(e["paths"]) == 1 else None
        fill0 = color_of(p0.get("fill"))
        if m and fill0 and float(m.group(1)) == vb["width"] and float(m.group(2)) == vb["height"] and not p0["stroke"]["weight"]:
            r = p0.get("cornerRounding", 0) * w / vb["width"]
            inner = f'<div class="box" style="background:{fill0};border-radius:{fmt(r)}px"></div>'
            return wrap(e, top, left, w, h, inner, ctx, rel)
        paths = []
        for p in e["paths"]:
            fc = color_of(p.get("fill")) or "none"
            sw = p["stroke"]["weight"]
            sc = p["stroke"]["color"].get("color", "#000") if sw else "none"
            extra = ' pathLength="1"' if fc == "none" and sw else ""
            paths.append(f'<path d="{p["d"]}" fill="{fc}" stroke="{sc}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round"{extra}/>')
            if ctx.pi == 5 and fc == "none" and sw:
                paths.append(f'<path class="hit" d="{p["d"]}" fill="none" stroke="transparent" stroke-width="26"/>')
        inner = (f'<svg viewBox="{fmt(vb["left"])} {fmt(vb["top"])} {fmt(vb["width"])} {fmt(vb["height"])}" '
                 f'preserveAspectRatio="none" width="100%" height="100%" overflow="visible">{"".join(paths)}</svg>')
        return wrap(e, top, left, w, h, inner, ctx, rel)
    if t == "line":
        s, en = e["start"], e["end"]
        x1, y1, x2, y2 = s["left"], s["top"], en["left"], en["top"]
        sw = e["stroke"]["weight"]
        L, T = min(x1, x2) - sw, min(y1, y2) - sw
        W, H = abs(x2 - x1) + 2 * sw, abs(y2 - y1) + 2 * sw
        col = e["stroke"]["color"].get("color", "#000")
        inner = (f'<svg viewBox="0 0 {fmt(W)} {fmt(H)}" width="100%" height="100%">'
                 f'<line x1="{fmt(x1 - L)}" y1="{fmt(y1 - T)}" x2="{fmt(x2 - L)}" y2="{fmt(y2 - T)}" stroke="{col}" stroke-width="{sw}"/></svg>')
        fake = dict(e, rotation=0)
        return wrap(fake, T, L, W, H, inner, ctx, rel)
    if t == "group":
        kids = "".join(render(c, ctx, rel=(top, left)) for c in e["children"])
        return wrap(e, top, left, w, h, kids, ctx, rel)
    if t == "rect":
        fill = e["fill"]
        if e["id"] in LOGO_IDS:
            return wrap(e, top, left, w, h, LOGO_SVG, ctx, rel, force_cls="logo-wrap")
        med = fill.get("media", {})
        mid = med.get("mediaId") or med.get("videoId")
        src = MEDIA.get(mid)
        ib = med.get("imageBox", {"top": 0, "left": 0, "width": w, "height": h})
        flip = ""
        if fill.get("flipX"):
            flip += "scaleX(-1) "
        if fill.get("flipY"):
            flip += "scaleY(-1)"
        if e["id"] in KWON:
            kind = KWON[e["id"]]
            inner = (f'<div class="cl"><img class="kwon {kind}" src="{src}" alt="미스터 권" draggable="false" '
                     f'style="left:{fmt(ib["left"])}px;top:{fmt(ib["top"])}px;width:{fmt(ib["width"])}px;height:{fmt(ib["height"])}px"></div>'
                     f'<div class="bubble"></div>')
            return wrap(e, top, left, w, h, inner, ctx, rel, force_cls="kwon-wrap" + (" b-side" if ctx.pi == 24 else ""))
        inner = (f'<img src="{src}" alt="" draggable="false" style="left:{fmt(ib["left"])}px;top:{fmt(ib["top"])}px;'
                 f'width:{fmt(ib["width"])}px;height:{fmt(ib["height"])}px;transform:{flip or "none"}">')
        return wrap(e, top, left, w, h, inner, ctx, rel, force_cls="imgbox")
    return ""


NEW_COVER = "PBfk6c60Y387kq1Y"
POS_PAGE = "PB1pVlz9LPrzdNvL"
k_page = 0
slides = []
for n, p in enumerate(pages, 1):
    if p["id"] == NEW_COVER:
        continue  # HTML에서는 뺌 (미스터 권 표지부터 시작)
    if p["id"] == POS_PAGE:
        pi = "pos"  # 새로 끼운 장: 뒤 장들의 번호(모션 규칙)는 그대로 둠
    else:
        k_page += 1
        pi = k_page
    ctx = Ctx(pi, p)
    bg = p["background"].get("color", {}).get("color", "#ffffff")
    body = []
    for idx, e in enumerate(p["elements"]):
        body.append(render(e, ctx))
        if pi == 4 and idx == 4:
            body.append(f'<svg class="el tl-svg" viewBox="0 0 1920 1080" width="1920" height="1080">'
                        f'<path class="tl-prog" d="{TL_PATH}" pathLength="1" fill="none" stroke="#1e6dea" stroke-width="8" stroke-linecap="round"/>'
                        f'<path class="tl-run" d="{TL_PATH} H1770" fill="none" stroke="none"/></svg>')
    if pi == 24:
        body.append('<div class="sparkles"></div>')
    title = p.get("title") or ""
    slides.append(f'<section class="slide" data-i="{pi}" data-title="{esc(title)}" style="background:{bg}">{"".join(body)}</section>')

tpl = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
out = tpl.replace("<!--SLIDES-->", "\n".join(slides)).replace("__TLPATH__", TL_PATH)
open(OUT, "w", encoding="utf-8").write(out)
print("ok", len(out) // 1024, "KB")
