"""팀숙지자료-과정편.md → 인쇄용 PDF (확인 문제 박스는 펼친 상태로).
실행: python make_pdf.py  (markdown 패키지 + Google Chrome 필요)
결과: 발표/팀숙지자료-과정편.pdf
      python make_pdf.py --compact → 발표/팀숙지자료-과정편-인쇄용.pdf (장마다 새 페이지 X, 빈 페이지 줄임)
"""
import pathlib, re, subprocess, sys, tempfile, markdown

ROOT = pathlib.Path(__file__).resolve().parents[2]  # 발표/
SRC = ROOT / "팀숙지자료-과정편.md"
COMPACT = "--compact" in sys.argv
OUT = ROOT / ("팀숙지자료-과정편-인쇄용.pdf" if COMPACT else "팀숙지자료-과정편.pdf")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

text = SRC.read_text(encoding="utf-8")
# <details> 박스 → 항상 보이는 박스
text = re.sub(r"<details>\s*<summary>(.*?)</summary>",
              lambda m: f'\n<div class="quiz" markdown="1">\n<p class="qt">{m.group(1).replace("(펼치기)", "").strip()}</p>\n',
              text)
text = text.replace("</details>", "\n</div>\n")
text = text.replace("펼쳐서 답 확인", "답은 → 뒤 (종이로 가리고 풀기)")

body = markdown.markdown(text, extensions=["tables", "md_in_html", "toc", "sane_lists"])

CSS = """
@page { size: A4; margin: 14mm 13mm 16mm; }
* { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: "Apple SD Gothic Neo", "Noto Sans KR", sans-serif; font-size: 10pt; line-height: 1.55; color: #1f2328; }
h1 { font-size: 20pt; border-bottom: 3px solid #1f6feb; padding-bottom: 6px; }
h2 { font-size: 15pt; break-before: page; border-left: 6px solid #1f6feb; padding: 2px 0 2px 10px; background: #f0f6ff; }
h3 { font-size: 12pt; margin-top: 16px; }
h2, h3 { break-after: avoid; }
p:has(+ table), p:has(+ img), p:has(+ p > img) { break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 9pt; }
th, td { border: 1px solid #c9d1d9; padding: 4px 6px; vertical-align: top; }
th { background: #eef2f6; }
tr, img, .quiz, blockquote { break-inside: avoid; }
img { max-width: 100%; max-height: 120mm; display: block; margin: 8px auto; }
blockquote { margin: 8px 0; padding: 6px 12px; border-left: 4px solid #d0d7de; background: #f6f8fa; color: #444; }
.quiz { border: 1.5px solid #2da44e; background: #f3fbf5; border-radius: 6px; padding: 4px 12px 2px; margin: 10px 0; }
.quiz .qt { font-weight: bold; color: #1a7f37; margin: 4px 0; }
code { background: #f0f0f0; padding: 0 3px; border-radius: 3px; font-size: 8.5pt; }
a { color: #0550ae; text-decoration: none; }
"""

if COMPACT:
    # 장마다 새 페이지로 넘기지 않고 이어서 인쇄 (제목은 다음 내용과 붙여 둠)
    CSS += """
h2 { break-before: auto; margin-top: 26px; }
h1 + blockquote + h2, body > h2:first-of-type { margin-top: 14px; }
img { max-height: 105mm; }
"""

html = f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<base href="{ROOT.as_uri()}/"><title>팀숙지자료 과정편</title><style>{CSS}</style></head>
<body>{body}</body></html>"""

with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
    f.write(html)
subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                "--allow-file-access-from-files", f"--print-to-pdf={OUT}", pathlib.Path(f.name).as_uri()],
               check=True, capture_output=True)

if COMPACT:
    # 오른쪽 아래 쪽 번호 (pymupdf 필요)
    import pymupdf
    doc = pymupdf.open(OUT)
    n = len(doc)
    for i, page in enumerate(doc, 1):
        r = page.rect
        page.insert_textbox(pymupdf.Rect(r.width - 140, r.height - 34, r.width - 36, r.height - 18),
                            f"{i} / {n}", fontsize=9, fontname="helv", color=(0.4, 0.4, 0.4), align=2)
    doc.saveIncr()
print(OUT)
