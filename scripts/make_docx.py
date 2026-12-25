#!/usr/bin/env python3
"""Convert a Markdown draft (CV, letter, proposal) to a clean .docx.

    python3 scripts/make_docx.py output/A001-example/cv.md [more.md ...]

Handles headings, paragraphs, lists, tables, links, **bold**, *italic* and
"left | 2024 - 2026" lines (the date is aligned to the right margin). Use it
when a portal wants Word, or to finish the layout by hand. For a PDF without
Word, make_print.py is quicker.
Requires python-docx (pip install python-docx).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mdlite  # noqa: E402

try:
    from docx import Document
    from docx.enum.text import WD_TAB_ALIGNMENT
    from docx.shared import Cm, Pt
except ImportError:
    sys.exit("python-docx is missing. Install it with: pip install python-docx")


def add_runs(par, line):
    for style, text, link in mdlite.inline(line):
        run = par.add_run(text)
        run.bold, run.italic = style == "b" or None, style == "i" or None
        address = link.replace("mailto:", "")
        if link and address.split("//")[-1].rstrip("/") not in text:  # a printed page cannot be clicked: show where it leads
            par.add_run(f" ({address})")


def convert(src):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2)
    sec.top_margin = sec.bottom_margin = Cm(1.8)
    text_width = sec.page_width - sec.left_margin - sec.right_margin
    base = doc.styles["Normal"]
    base.font.name, base.font.size = "Calibri", Pt(10.5)
    base.paragraph_format.space_after = Pt(4)

    for kind, content in mdlite.blocks(src.read_text(encoding="utf-8")):
        if kind in ("h1", "h2", "h3"):
            doc.add_heading("".join(text for _, text, _ in mdlite.inline(content)), level=int(kind[1]) - 1)
        elif kind == "p":
            par = doc.add_paragraph()
            for i, line in enumerate(content):
                if i:
                    par.add_run().add_break()
                add_runs(par, line)
        elif kind in ("li", "ol"):
            par = doc.add_paragraph(style="List Number" if kind == "ol" else "List Bullet 2" if content[0] else "List Bullet")
            par.paragraph_format.space_after = Pt(1)
            add_runs(par, content[1])
        elif kind == "row":
            par = doc.add_paragraph()
            par.paragraph_format.tab_stops.add_tab_stop(text_width, WD_TAB_ALIGNMENT.RIGHT)
            add_runs(par, content[0])
            par.add_run("\t")
            add_runs(par, content[1])
        else:
            table = doc.add_table(rows=0, cols=max(map(len, content)), style="Light List")
            for row in content:
                for cell, text in zip(table.add_row().cells, row):
                    add_runs(cell.paragraphs[0], text)

    out = src.with_suffix(".docx")
    doc.save(out)
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for arg in sys.argv[1:]:
        print(f"Wrote {convert(Path(arg))}")
