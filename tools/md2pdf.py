#!/usr/bin/env python3
"""한국어 Markdown → PDF (reportlab, Markdown 부분집합). writeup·기획서 렌더링용.

    python tools/md2pdf.py docs/writeup-10p.md docs/writeup-10p.pdf "마감지기 — 2026 LangChain Personal Agent Hackathon"
"""
import re
import sys

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate,
                                Paragraph, Spacer, Table, TableStyle, HRFlowable)

REG = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
SER = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"
pdfmetrics.registerFont(TTFont("KR", REG))
pdfmetrics.registerFont(TTFont("KRS", SER))
pdfmetrics.registerFontFamily("KR", normal="KR", bold="KR", italic="KR", boldItalic="KR")
pdfmetrics.registerFontFamily("KRS", normal="KRS", bold="KRS", italic="KRS", boldItalic="KRS")

ACCENT = colors.HexColor("#1F3A93")
GREY = colors.HexColor("#5A5A5A")

body = ParagraphStyle("body", fontName="KR", fontSize=10.4, leading=17.4,
                      spaceAfter=5, wordWrap="CJK", alignment=0)
title = ParagraphStyle("title", fontName="KRS", fontSize=19, leading=25,
                       textColor=ACCENT, spaceAfter=4, wordWrap="CJK")
subtitle = ParagraphStyle("subtitle", fontName="KR", fontSize=11, leading=17,
                          textColor=GREY, spaceAfter=10, wordWrap="CJK")
h1 = ParagraphStyle("h1", fontName="KRS", fontSize=13, leading=19,
                    textColor=ACCENT, spaceBefore=11, spaceAfter=5, wordWrap="CJK")
h2 = ParagraphStyle("h2", fontName="KR", fontSize=10.6, leading=16,
                    textColor=colors.HexColor("#111111"), spaceBefore=8, spaceAfter=3,
                    wordWrap="CJK")
quote = ParagraphStyle("quote", fontName="KR", fontSize=10.1, leading=16.6,
                       leftIndent=9, rightIndent=4, textColor=colors.HexColor("#333333"),
                       backColor=colors.HexColor("#F2F4F9"), borderPadding=6,
                       spaceAfter=7, wordWrap="CJK")
bullet = ParagraphStyle("bullet", parent=body, leftIndent=13, bulletIndent=2,
                        spaceAfter=3.5)
cell = ParagraphStyle("cell", fontName="KR", fontSize=9.2, leading=13.6, wordWrap="CJK")
cellh = ParagraphStyle("cellh", fontName="KR", fontSize=9.2, leading=13.6,
                       textColor=colors.white, wordWrap="CJK")


def inline(text):
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = text.replace("`", "")
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return text


def build_table(rows, avail):
    widths = None
    if rows and rows[0]:
        ncol = len(rows[0])
        lens = [max(len(r[i]) if i < len(r) else 0 for r in rows) for i in range(ncol)]
        total = sum(lens) or 1
        widths = [max(avail * 0.11, avail * l / total) for l in lens]
        scale = avail / sum(widths)
        widths = [w * scale for w in widths]
    data = []
    for ri, row in enumerate(rows):
        style = cellh if ri == 0 else cell
        data.append([Paragraph(inline(c), style) for c in row])
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B9C1D4")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F8FB")]),
    ]))
    return t


def parse(md, avail):
    flow = []
    lines = md.split("\n")
    i = 0
    first_h1 = True
    while i < len(lines):
        line = lines[i].rstrip()
        s = line.strip()
        if not s:
            i += 1
            continue
        if s.startswith("|") and i + 1 < len(lines) and set(lines[i + 1].strip()) <= set("|-: "):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if cells and all(c and set(c) <= set("-: ") for c in cells):
                    i += 1
                    continue
                rows.append(cells)
                i += 1
            flow.append(Spacer(1, 3))
            flow.append(build_table(rows, avail))
            flow.append(Spacer(1, 7))
            continue
        if s.startswith("### "):
            flow.append(Paragraph(inline(s[4:]), h2))
        elif s.startswith("## "):
            flow.append(Paragraph(inline(s[3:]), h1))
        elif s.startswith("# "):
            if first_h1:
                flow.append(Paragraph(inline(s[2:]), title))
                first_h1 = False
            else:
                flow.append(Paragraph(inline(s[2:]), h1))
        elif s.startswith("> "):
            chunk = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                chunk.append(lines[i].strip().lstrip("> ").strip())
                i += 1
            flow.append(Paragraph(inline(" ".join(chunk)), quote))
            continue
        elif s == "---":
            flow.append(Spacer(1, 4))
            flow.append(HRFlowable(width="100%", thickness=0.6,
                                   color=colors.HexColor("#C6CCDA")))
            flow.append(Spacer(1, 6))
        elif re.match(r"^[-*] ", s):
            text = re.sub(r"^[-*] ", "", s)
            flow.append(Paragraph(inline(text), bullet, bulletText="•"))
        elif re.match(r"^\d+\. ", s):
            num, text = s.split(". ", 1)
            flow.append(Paragraph(inline(text), bullet, bulletText=num + "."))
        else:
            chunk = [s]
            i += 1
            while i < len(lines) and lines[i].strip() and not re.match(
                    r"^(#|>|\||-|\d+\.|---)", lines[i].strip()):
                chunk.append(lines[i].strip())
                i += 1
            flow.append(Paragraph(inline(" ".join(chunk)), body))
            continue
        i += 1
    return flow


HEADER = "마감지기 — 2026 LangChain Personal Agent Hackathon"


def main(src, dst, subtitle_text=None):
    width, height = A4
    margin = 19 * mm
    avail = width - 2 * margin

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("KR", 7.6)
        canvas.setFillColor(GREY)
        canvas.drawString(margin, 11 * mm, HEADER)
        canvas.drawRightString(width - margin, 11 * mm, "%d" % doc.page)
        canvas.restoreState()

    doc = BaseDocTemplate(dst, pagesize=A4, leftMargin=margin, rightMargin=margin,
                          topMargin=margin, bottomMargin=16 * mm,
                          title=HEADER,
                          author="이용균")
    frame = Frame(margin, 16 * mm, avail, height - margin - 16 * mm, id="f")
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=on_page)])

    md = open(src, encoding="utf-8").read()
    flow = parse(md, avail)
    if subtitle_text:
        flow.insert(1, Paragraph(subtitle_text, subtitle))
    doc.build(flow)
    print("wrote", dst)


if __name__ == "__main__":
    if len(sys.argv) > 3:
        globals()["HEADER"] = sys.argv[3]
    main(sys.argv[1], sys.argv[2])
