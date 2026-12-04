# -*- coding: utf-8 -*-
"""Render the Greek session report as a searchable PDF with embedded fonts."""

import os
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

DEPS = Path(os.environ.get("TEMP", ".")) / "eclypse-pdf-libs"
sys.path.insert(0, str(DEPS))

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.platypus import (
    BaseDocTemplate, Frame, KeepTogether, PageBreak, PageTemplate, Paragraph,
    Preformatted, Spacer, Table, TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "tcp_echo_server_guide_el.txt"
OUTPUT = ROOT / "tcp_echo_server_guide_el.pdf"
NAVY = colors.HexColor("#142C43")
TEAL = colors.HexColor("#007F86")
TEXT = colors.HexColor("#243647")
GREY = colors.HexColor("#617487")
PALE = colors.HexColor("#F1F6F9")
PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 49
WIDTH = PAGE_WIDTH - MARGIN * 2


def setup_fonts():
    font_dir = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for name, file in [("Arial", "arial.ttf"), ("ArialBold", "arialbd.ttf"),
                       ("ArialItalic", "ariali.ttf"), ("Code", "consola.ttf")]:
        pdfmetrics.registerFont(TTFont(name, str(font_dir / file)))
    pdfmetrics.registerFontFamily("Arial", normal="Arial", bold="ArialBold",
                                  italic="ArialItalic", boldItalic="ArialBold")


setup_fonts()
BODY = ParagraphStyle("Body", fontName="Arial", fontSize=10.4, leading=15.2,
                      textColor=TEXT, spaceAfter=8.5, splitLongWords=True,
                      allowWidows=0, allowOrphans=0)
HEADING = ParagraphStyle("Section", fontName="ArialBold", fontSize=14.2,
                         leading=19, textColor=NAVY, spaceBefore=19,
                         spaceAfter=11, keepWithNext=True)
CELL = ParagraphStyle("Cell", parent=BODY, fontSize=9.0, leading=12.4,
                      spaceAfter=0, allowWidows=1, allowOrphans=1)
CELL_HEAD = ParagraphStyle("CellHead", parent=CELL, fontName="ArialBold",
                           textColor=colors.white)
CODE = ParagraphStyle("CodeBlock", fontName="Code", fontSize=7.8, leading=11.2,
                      textColor=NAVY, backColor=PALE, borderPadding=10,
                      spaceBefore=4, spaceAfter=13)


def markup(text):
    escaped = escape(text)
    return re.sub(r"https://[^\s]+", lambda match:
                  '<link href="{0}" color="#007F86">{0}</link>'.format(match.group()),
                  escaped)


class Report(BaseDocTemplate):
    def __init__(self, path):
        super().__init__(str(path), pagesize=A4, leftMargin=MARGIN,
                         rightMargin=MARGIN, topMargin=57, bottomMargin=48,
                         title="TCP Echo Server στο Eclypse Z7 — Αναλυτική υλοποίηση",
                         author="Τεχνική καταγραφή της υλοποίησης στο εργαστήριο",
                         subject="Vitis 2023.1, FreeRTOS, lwIP και πραγματικές δοκιμές",
                         pageCompression=1)
        frame = Frame(MARGIN, 48, WIDTH, PAGE_HEIGHT - 105,
                      leftPadding=0, bottomPadding=0, rightPadding=0, topPadding=0)
        self.addPageTemplates(PageTemplate(id="Report", frames=frame,
                                          onPage=self.decorate))

    def decorate(self, canvas, doc):
        canvas.saveState()
        if doc.page > 1:
            canvas.setFillColor(TEAL)
            canvas.rect(0, PAGE_HEIGHT - 8, PAGE_WIDTH, 8, fill=1, stroke=0)
            canvas.setFont("Arial", 8.5)
            canvas.setFillColor(GREY)
            canvas.drawString(MARGIN, PAGE_HEIGHT - 33,
                              "Eclypse Z7  /  TCP Echo Server  /  Vitis 2023.1")
        canvas.setStrokeColor(colors.HexColor("#D8E3EA"))
        canvas.line(MARGIN, 33, PAGE_WIDTH - MARGIN, 33)
        canvas.setFont("Arial", 8)
        canvas.setFillColor(GREY)
        canvas.drawString(MARGIN, 20, "Υλοποίηση και δοκιμές: 02.12.2026")
        canvas.drawRightString(PAGE_WIDTH - MARGIN, 20, "Σελίδα {}".format(doc.page))
        canvas.restoreState()

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name == "Section":
            text = flowable.getPlainText()
            key = "section-" + text.split(".", 1)[0]
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level=0, closed=False)
            self.notify("TOCEntry", (0, text, self.page, key))


def text_center(drawing, x, y, text, size=9, font="Arial", color=TEXT):
    drawing.add(String(x, y, text, fontName=font, fontSize=size,
                       fillColor=color, textAnchor="middle"))


def double_arrow(drawing, start, end, y, color=TEAL, dash=None):
    drawing.add(Line(start, y, end, y, strokeColor=color, strokeWidth=1.5,
                     strokeDashArray=dash))
    drawing.add(Polygon([end, y, end-5, y+3, end-5, y-3], fillColor=color,
                        strokeColor=color))
    drawing.add(Polygon([start, y, start+5, y+3, start+5, y-3], fillColor=color,
                        strokeColor=color))


def topology():
    drawing = Drawing(WIDTH, 212)
    boxes = [(0, 127, 145, 68), (195, 127, 100, 68), (345, 127, WIDTH-345, 68)]
    for x, y, width, height in boxes:
        drawing.add(Rect(x, y, width, height, rx=6, ry=6, fillColor=PALE,
                         strokeColor=colors.HexColor("#B5CBD7")))
    text_center(drawing, 72.5, 177, "Υπολογιστής", 11, "ArialBold")
    text_center(drawing, 72.5, 159, "TP-LINK USB Ethernet", 8)
    text_center(drawing, 72.5, 142, "10.10.10.101", 9)
    text_center(drawing, 245, 169, "Switch", 11, "ArialBold")
    text_center(drawing, 245, 148, "Εργαστηρίου", 8.5)
    text_center(drawing, 420, 177, "Eclypse Z7", 11, "ArialBold")
    text_center(drawing, 420, 159, "TCP server  /  port 7", 8)
    text_center(drawing, 420, 142, "10.10.10.110", 9)
    double_arrow(drawing, 148, 192, 154)
    double_arrow(drawing, 298, 342, 154)
    text_center(drawing, 170, 170, "Ethernet", 7.5)
    text_center(drawing, 320, 170, "Ethernet", 7.5)
    for y, color, label in [(81, colors.HexColor("#4C68A0"),
                             "USB–JTAG  ·  φόρτωση / debugging"),
                            (35, colors.HexColor("#80618D"),
                             "USB–UART  ·  COM7 / μηνύματα εκκίνησης")]:
        drawing.add(Line(72.5, 125, 72.5, y, strokeColor=color, strokeWidth=1))
        drawing.add(Line(420, 125, 420, y, strokeColor=color, strokeWidth=1))
        double_arrow(drawing, 72.5, 420, y, color, [4, 3])
        text_center(drawing, 246, y + 9, label, 8.7, color=color)
    return drawing


def make_table(lines):
    rows = [[cell.strip() for cell in line.split(" | ")] for line in lines]
    count = len(rows[0])
    assert all(len(row) == count for row in rows), rows
    if count == 2:
        fractions = [0.37, 0.63]
        if rows[0][0].startswith("Αρχείο"):
            fractions = [0.47, 0.53]
    else:
        fractions = [0.28, 0.28, 0.44]
        if rows[0][0] == "Σύνδεση":
            fractions = [0.17, 0.44, 0.39]
        if rows[0][0].startswith("Payload"):
            fractions = [0.37, 0.17, 0.46]
    data = [[Paragraph(markup(cell), CELL_HEAD if index == 0 else CELL)
             for cell in row] for index, row in enumerate(rows)]
    result = Table(data, colWidths=[WIDTH * x for x in fractions],
                   repeatRows=1, hAlign="LEFT", splitByRow=1)
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, TEAL),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#DCE5EB")),
    ]))
    return result


def code_block(lines):
    # Wrap only for display. The plain-text source keeps the original commands.
    wrapped = []
    max_width = WIDTH - 24
    for line in lines:
        prefix = ""
        while pdfmetrics.stringWidth(prefix + line, "Code", CODE.fontSize) > max_width:
            end = len(line)
            while pdfmetrics.stringWidth(prefix + line[:end], "Code", CODE.fontSize) > max_width:
                end -= 1
            split = line.rfind(" ", 0, end + 1)
            if split > max(12, end // 2):
                end = split
            wrapped.append(prefix + line[:end])
            line = line[end:].lstrip()
            prefix = "    "
        wrapped.append(prefix + line)
    return Preformatted("\n".join(wrapped), CODE, dedent=0)


def build():
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    cover_title = ParagraphStyle("CoverTitle", parent=HEADING, fontSize=29,
                                 leading=36, spaceBefore=0, spaceAfter=18)
    cover_subtitle = ParagraphStyle("CoverSubtitle", parent=BODY, fontSize=15,
                                    leading=22, textColor=GREY, spaceAfter=25)
    label = ParagraphStyle("Label", parent=BODY, fontSize=10,
                            textColor=TEAL, fontName="ArialBold", spaceAfter=17)
    story = [Spacer(1, 69), Paragraph("ΕΡΓΑΣΤΗΡΙΑΚΟΣ ΟΔΗΓΟΣ", label),
             Paragraph(escape(lines[0]), cover_title),
             Paragraph(escape(lines[1]), cover_subtitle),
             Paragraph(escape(lines[2]), BODY), Spacer(1, 30)]
    overview = [
        [Paragraph("Πλατφόρμα", CELL_HEAD), Paragraph("Επαληθευμένη ρύθμιση", CELL_HEAD)],
        [Paragraph("Board / toolchain", CELL), Paragraph("Digilent Eclypse Z7 · Vitis Classic 2023.1", CELL)],
        [Paragraph("Λογισμικό", CELL), Paragraph("FreeRTOS + lwIP 2.1.3 · Cortex-A9 #0", CELL)],
        [Paragraph("Δίκτυο", CELL), Paragraph("PC 10.10.10.101 → switch → board 10.10.10.110:7", CELL)],
        [Paragraph("Έλεγχοι", CELL), Paragraph("72 περιπτώσεις συνδέσεων + 8 επιπλέον ανταλλαγές από 4 ταυτόχρονους workers", CELL)],
    ]
    cover_table = Table(overview, colWidths=[145, WIDTH - 145])
    cover_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PALE, colors.white]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("RIGHTPADDING", (0, 0), (-1, -1), 11),
        ("TOPPADDING", (0, 0), (-1, -1), 11),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 11),
    ]))
    story.extend([cover_table, Spacer(1, 28), Paragraph(
        "Καταγραφή των πραγματικών βημάτων και διορθώσεων, με επεξήγηση των εννοιών, "
        "εντολές αναπαραγωγής, τεκμήρια και σαφή όρια των δοκιμών.", BODY), PageBreak()])
    story.append(Paragraph("Περιεχόμενα", ParagraphStyle("TOCTitle", parent=HEADING)))
    toc = TableOfContents()
    toc.levelStyles = [ParagraphStyle("TOC", fontName="Arial", fontSize=9.6,
                                      leading=13.5, textColor=TEXT,
                                      leftIndent=0, firstLineIndent=0,
                                      spaceBefore=2, spaceAfter=1)]
    toc.dotsMinLevel = 0
    story.extend([toc, PageBreak()])
    buffer = []

    def flush():
        if buffer:
            story.append(Paragraph(markup(" ".join(buffer)), BODY))
            buffer.clear()

    index = 3
    while index < len(lines):
        line = lines[index]
        if not line.strip():
            flush()
        elif re.match(r"^\d+\.\s", line):
            flush()
            story.append(Paragraph(escape(line), HEADING))
        elif line == "::diagram":
            flush()
            story.extend([topology(), Spacer(1, 8)])
        elif line in ("::table", "::code"):
            flush()
            mode = line
            block = []
            index += 1
            while index < len(lines) and lines[index] != "::end":
                block.append(lines[index])
                index += 1
            if mode == "::table":
                story.extend([make_table(block), Spacer(1, 12)])
            else:
                story.append(code_block(block))
        else:
            buffer.append(line)
        index += 1
    flush()
    doc = Report(OUTPUT)
    doc.multiBuild(story)
    print("Created {} ({} bytes)".format(OUTPUT, OUTPUT.stat().st_size))


if __name__ == "__main__":
    build()
