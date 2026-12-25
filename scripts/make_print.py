#!/usr/bin/env python3
"""Turn a Markdown draft (CV, letter, proposal) into a clean A4 page for printing.

    python3 scripts/make_print.py output/A001-example/cv.md [more.md ...]

Writes cv.html next to cv.md. Open it in any browser and choose Print, then
"Save as PDF": nothing to install. The page shows its length and word count on
screen; neither is printed. One column, real text, standard headings, so
portals that read PDFs automatically can read it.

For layout by hand, use make_docx.py instead.
"""
import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mdlite  # noqa: E402

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
@page{size:A4;margin:18mm 20mm 17mm}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:#e9e8e4;color:#16181a;font:10.5pt/1.42 Charter,"Bitstream Charter","Iowan Old Style","Source Serif 4",Cambria,Georgia,serif;font-kerning:normal}
.sheet{width:210mm;max-width:100%;min-height:297mm;margin:0 auto 24px;padding:18mm 20mm 17mm;background:#fff;box-shadow:0 1px 6px rgba(0,0,0,.16)}
h1{font-size:19pt;line-height:1.15;margin:0 0 3pt;font-weight:700;letter-spacing:-.005em}
h2{font-size:11.5pt;margin:13pt 0 4pt;padding-bottom:2pt;border-bottom:.6pt solid #8a8f94;font-weight:700}
h3{font-size:10.5pt;margin:8pt 0 2pt;font-weight:700}
h2,h3{break-after:avoid}
p{margin:0 0 5pt;orphans:2;widows:2}
ul,ol{margin:1pt 0 5pt;padding-left:14pt}
li{margin:0 0 2pt;break-inside:avoid}
li>ul{margin:2pt 0}
a{color:inherit;text-decoration:none;border-bottom:.4pt solid #9aa0a6}
.row{display:flex;justify-content:space-between;gap:12pt;margin:6pt 0 1pt;break-inside:avoid;break-after:avoid}
.row span:last-child{white-space:nowrap}
table{border-collapse:collapse;width:100%;margin:4pt 0 8pt;font-size:9.5pt}
th,td{text-align:left;vertical-align:top;padding:3pt 6pt 3pt 0;border-bottom:.4pt solid #c5c9cd}
.letter p,.letter ul,.letter ol{margin-bottom:8pt}
.letter,.proposal{font-size:11pt;line-height:1.5}
.letter h1{font-size:14pt}
.bar{font:14px/1.4 system-ui,sans-serif;max-width:210mm;margin:0 auto;padding:14px 4px;display:flex;gap:16px;align-items:center;flex-wrap:wrap;color:#3c4247}
.bar button{font:inherit;font-weight:600;color:#fff;background:#1f5f8b;border:0;border-radius:6px;padding:8px 14px;cursor:pointer}
.bar button:focus-visible{outline:3px solid #9cc4e0;outline-offset:2px}
@media (max-width:700px){.sheet{padding:24px 18px;min-height:0}.bar{padding:12px 18px}}
@media print{body{background:#fff}.bar{display:none}.sheet{width:auto;min-height:0;margin:0;padding:0;box-shadow:none}}
</style>
</head>
<body>
<div class="bar"><button type="button" onclick="print()">Print or save as PDF</button><span id="length">__WORDS__ words</span></div>
<main class="sheet __KIND__">
__BODY__
</main>
<script>
addEventListener("load", () => {
  const s = document.querySelector(".sheet"), mm = s.offsetWidth / 210, pad = 35 * mm;
  if (innerWidth <= 700) return;
  s.style.minHeight = 0;
  const pages = (s.scrollHeight - pad) / (262 * mm);
  s.style.minHeight = "";
  document.getElementById("length").textContent += ", about " + (pages < 1 ? "one page" : pages.toFixed(1) + " pages");
});
</script>
</body>
</html>
"""


def spans(text):
    out = []
    for style, part, link in mdlite.inline(text):
        part = html.escape(part)
        part = f"<strong>{part}</strong>" if style == "b" else f"<em>{part}</em>" if style == "i" else part
        out.append(f'<a href="{html.escape(link, quote=True)}">{part}</a>' if link else part)
    return "".join(out)


def body(text):
    out, lists = [], []

    def close(depth=0):
        while len(lists) > depth:
            out.append(f"</li></{lists.pop()}>")

    for kind, content in mdlite.blocks(text):
        if kind in ("li", "ol"):
            tag, level = ("ol", 0) if kind == "ol" else ("ul", content[0])
            level = min(level, len(lists))
            close(level + 1)
            if len(lists) == level + 1 and lists[-1] != tag:
                close(level)
            if len(lists) == level + 1:
                out.append("</li>")
            else:
                out.append(f'<ol start="{content[0]}">' if tag == "ol" else "<ul>")
                lists.append(tag)
            out.append(f"<li>{spans(content[1])}")
            continue
        close()
        if kind == "p":
            out.append("<p>" + "<br>\n".join(map(spans, content)) + "</p>")
        elif kind == "row":
            out.append(f'<div class="row"><span>{spans(content[0])}</span><span>{spans(content[1])}</span></div>')
        elif kind == "table":
            head, *rest = content
            out.append("<table><thead><tr>" + "".join(f"<th>{spans(c)}</th>" for c in head) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{spans(c)}</td>" for c in row) + "</tr>" for row in rest) + "</tbody></table>")
        else:
            out.append(f"<{kind}>{spans(content)}</{kind}>")
    close()
    return "\n".join(out)


def convert(src):
    text = src.read_text(encoding="utf-8")
    name = src.stem.lower()
    kind = "cv" if "cv" in name or "resume" in name else "proposal" if "proposal" in name or "statement" in name else "letter"
    title = next((content for k, content in mdlite.blocks(text) if k == "h1"), "")
    title = "".join(t for _, t, _ in mdlite.inline(title)) or src.stem.replace("-", " ")
    page = PAGE.replace("__TITLE__", html.escape(title)).replace("__KIND__", kind).replace("__WORDS__", f"{mdlite.words(text):,}").replace("__BODY__", body(text))
    out = src.with_suffix(".html")
    out.write_text(page, encoding="utf-8")
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for arg in sys.argv[1:]:
        print(f"Wrote {convert(Path(arg))}: open it in a browser, then Print > Save as PDF")
