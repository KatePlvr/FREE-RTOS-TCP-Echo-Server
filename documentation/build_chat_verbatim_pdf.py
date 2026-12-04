# -*- coding: utf-8 -*-
"""Faithfully render the attached chat text, including encoded quote questions.

No project files or source text are edited. The original attachment is embedded
inside the PDF as well. Formatting is reconstructed from Markdown and code is
highlighted because a text/plain export does not retain original CSS colors.
"""

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(os.environ.get("TEMP", ".")) / "eclypse-pdf-libs"))

from markdown_it import MarkdownIt
from pygments import lex
from pygments.lexers import get_lexer_by_name
from pygments.lexers.special import TextLexer
from pygments.styles import get_style_by_name
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Flowable, Frame, Indenter, PageTemplate, Paragraph, Spacer,
    Table, TableStyle,
)

ROOT = Path(__file__).resolve().parent
SOURCE = Path(r"C:\Users\plevri\.t3\userdata\attachments\c48491f1-1251-4299-bc77-0a9f2afe6ad1-1ab05272-2c03-491e-8907-0fb6c4b937a2-txt.txt")
OUTPUT = ROOT / "tcp_echo_chat_verbatim_el.pdf"
DRAFT = ROOT / "tcp_echo_chat_verbatim_layout.pdf"
MANIFEST = ROOT / "chat_verbatim_validation.json"
EXPECTED = ROOT / "chat_verbatim_expected.json"
PAGE_W, PAGE_H = A4
MARGIN = 45
WIDTH = PAGE_W - 2 * MARGIN
MD = MarkdownIt("commonmark", {"html": False}).enable("table")
HIGHLIGHT = get_style_by_name("github-dark")
QUOTE_RE = re.compile(r"\[Assistant quote\]\((t3-citation://[^\n]*?)\)")
TIME_RE = re.compile(r"^(?:\d{1,2}/\d{1,2}\s+)?\d{1,2}:\d{2}\s+[AP]M$")


def fonts():
    directory = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for name, file in [("Chat", "arial.ttf"), ("ChatBold", "arialbd.ttf"),
                       ("ChatItalic", "ariali.ttf"), ("ChatBoldItalic", "arialbi.ttf"),
                       ("Code", "consola.ttf"), ("CodeBold", "consolab.ttf"),
                       ("CodeItalic", "consolai.ttf"), ("CodeBoldItalic", "consolaz.ttf")]:
        pdfmetrics.registerFont(TTFont(name, str(directory / file)))
    pdfmetrics.registerFontFamily("Chat", normal="Chat", bold="ChatBold",
                                  italic="ChatItalic", boldItalic="ChatBoldItalic")
    pdfmetrics.registerFontFamily("Code", normal="Code", bold="CodeBold",
                                  italic="CodeItalic", boldItalic="CodeBoldItalic")


fonts()
BODY = ParagraphStyle("Body", fontName="Chat", fontSize=10.4, leading=15.2,
                      textColor=colors.HexColor("#20262D"), spaceAfter=8,
                      allowWidows=0, allowOrphans=0, splitLongWords=True)
HEADING = ParagraphStyle("Heading", parent=BODY, fontName="ChatBold", fontSize=11.8,
                         leading=17.2, spaceBefore=12, spaceAfter=8, keepWithNext=True)
QUOTE = ParagraphStyle("Quote", parent=BODY, fontSize=9.6, leading=14.1,
                       textColor=colors.HexColor("#526172"), spaceAfter=5)
QUOTE_HEADING = ParagraphStyle("QuoteHeading", parent=QUOTE, fontName="ChatBold",
                               fontSize=10.2, spaceBefore=7, keepWithNext=True)
QUESTION = ParagraphStyle("Question", parent=BODY, leftIndent=27, rightIndent=0,
                          backColor=colors.HexColor("#EDF3F7"), borderPadding=10,
                          borderRadius=7, spaceBefore=13, spaceAfter=13)
TIME = ParagraphStyle("Time", parent=BODY, fontSize=8.2, leading=11,
                      textColor=colors.HexColor("#7C8690"), spaceBefore=3, spaceAfter=10)
CELL = ParagraphStyle("Cell", parent=BODY, fontSize=9.3, leading=13.2, spaceAfter=0,
                      allowWidows=1, allowOrphans=1)
CELL_HEAD = ParagraphStyle("CellHead", parent=CELL, fontName="ChatBold")
QUOTE_LABEL = ParagraphStyle("QuoteLabel", parent=TIME, fontName="ChatBold",
                             spaceBefore=10, spaceAfter=6)


class ChatDoc(BaseDocTemplate):
    def __init__(self, path):
        super().__init__(str(path), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                         topMargin=36, bottomMargin=39, pageCompression=1,
                         title="Συνομιλία για TCP Echo Server — αυτούσιο κείμενο",
                         author="Μεταφορά του συνημμένου pasted-text.txt")
        frame = Frame(MARGIN, 39, WIDTH, PAGE_H - 75,
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates(PageTemplate(id="Chat", frames=frame, onPage=self.footer))

    @staticmethod
    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Chat", 8)
        canvas.setFillColor(colors.HexColor("#8B949E"))
        canvas.drawRightString(PAGE_W-MARGIN, 20, str(doc.page))
        canvas.restoreState()


class QuoteParagraph(Paragraph):
    def draw(self):
        canvas = self.canv
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#C9D1D9"))
        canvas.setLineWidth(2)
        canvas.line(-9, -1, -9, self.height + 2)
        canvas.restoreState()
        super().draw()


class CodeBox(Flowable):
    """Dark, syntax-colored code, with safe wrapping and page splitting."""
    font_size = 8.6
    line_height = 12.2
    header = 23
    padding = 12

    def __init__(self, text, language="", prepared=None):
        super().__init__()
        self.text = text
        self.language = language or "text"
        self.prepared = prepared
        self.lines = None
        self.spaceBefore = 4
        self.spaceAfter = 13

    def _styled_lines(self):
        try:
            lexer = get_lexer_by_name(self.language, stripnl=False, ensurenl=False)
        except Exception:
            lexer = TextLexer(stripnl=False, ensurenl=False)
        lines = [[]]
        for token, value in lex(self.text, lexer):
            style = HIGHLIGHT.style_for_token(token)
            color = colors.HexColor("#" + (style.get("color") or "E6EDF3"))
            font = "CodeBold" if style.get("bold") else "Code"
            for char in value:
                if char == "\n":
                    lines.append([])
                else:
                    lines[-1].append((char, color, font))
        if lines and not lines[-1] and self.text.endswith("\n"):
            lines.pop()
        return lines or [[]]

    def wrap(self, availWidth, availHeight):
        self.width = availWidth
        if self.prepared is not None:
            self.lines = self.prepared
        else:
            maximum = availWidth - self.padding * 2
            wrapped = []
            for line in self._styled_lines():
                current, used = [], 0
                for char, color, font in line:
                    width = pdfmetrics.stringWidth(char, font, self.font_size)
                    if current and used + width > maximum:
                        wrapped.append(current)
                        current, used = [], 0
                    current.append((char, color, font))
                    used += width
                wrapped.append(current)
            self.lines = wrapped
        self.height = self.header + self.padding * 2 + len(self.lines) * self.line_height
        return self.width, self.height

    def split(self, availWidth, availHeight):
        self.wrap(availWidth, availHeight)
        # Keep examples together whenever the complete box fits on a fresh page.
        if self.prepared is None and self.height <= PAGE_H - 75 and self.height > availHeight:
            return []
        count = int((availHeight - self.header - self.padding * 2) // self.line_height)
        if count < 1:
            return []
        if count >= len(self.lines):
            return [self]
        return [CodeBox("", self.language, self.lines[:count]),
                CodeBox("", self.language, self.lines[count:])]

    def draw(self):
        canvas = self.canv
        canvas.saveState()
        canvas.setFillColor(colors.HexColor("#0D1117"))
        canvas.roundRect(0, 0, self.width, self.height, 5, fill=1, stroke=0)
        canvas.setFillColor(colors.HexColor("#161B22"))
        canvas.roundRect(0, self.height-self.header, self.width, self.header,
                         5, fill=1, stroke=0)
        canvas.rect(0, self.height-self.header, self.width, 6, fill=1, stroke=0)
        canvas.setFont("Chat", 8)
        canvas.setFillColor(colors.HexColor("#AAB5C1"))
        canvas.drawString(self.padding, self.height-15, self.language)
        y = self.height - self.header - self.padding - self.font_size
        for line in self.lines:
            x = self.padding
            # Draw contiguous spans rather than individual characters.
            spans = []
            for char, color, font in line:
                if spans and spans[-1][1:] == [color, font]:
                    spans[-1][0] += char
                else:
                    spans.append([char, color, font])
            for text, color, font in spans:
                canvas.setFont(font, self.font_size)
                canvas.setFillColor(color)
                canvas.drawString(x, y, text)
                x += pdfmetrics.stringWidth(text, font, self.font_size)
            y -= self.line_height
        canvas.restoreState()


def inline(tokens):
    output, plain = [], []
    for token in tokens or []:
        kind = token.type
        if kind == "text":
            output.append(escape(token.content))
            plain.append(token.content)
        elif kind == "code_inline":
            output.append('<font name="Code" size="9.3" backColor="#EEF1F4">' +
                          escape(token.content) + '</font>')
            plain.append(token.content)
        elif kind == "strong_open":
            output.append("<b>")
        elif kind == "strong_close":
            output.append("</b>")
        elif kind == "em_open":
            output.append("<i>")
        elif kind == "em_close":
            output.append("</i>")
        elif kind == "link_open":
            href = escape(token.attrGet("href") or "", {'"': '&quot;'})
            output.append('<link href="{}" color="#18758A">'.format(href))
        elif kind == "link_close":
            output.append("</link>")
        elif kind in ("softbreak", "hardbreak"):
            output.append("<br/>" if kind == "hardbreak" else " ")
            plain.append("\n" if kind == "hardbreak" else " ")
        elif kind == "image":
            output.append(escape(token.content))
            plain.append(token.content)
        else:
            output.append(escape(token.content))
            plain.append(token.content)
    return "".join(output), "".join(plain)


class Renderer:
    def __init__(self):
        self.story = []
        self.units = []
        self.quote_count = 0
        self.question_count = 0
        self.code_count = 0
        self.table_count = 0
        self.timestamps = 0
        self.citations = []
        self.message_role = None

    def record(self, text, kind):
        self.units.append({"kind": kind, "text": text})

    def paragraph(self, content, style=BODY, quote=False, heading=False):
        tokens = MD.parseInline(content)[0].children
        rich, plain = inline(tokens)
        if not plain.strip():
            return
        self.record(plain, "question" if style.name == "Question" else "paragraph")
        if style.name == "Question":
            self.question_count += 1
        cls = QuoteParagraph if quote else Paragraph
        self.story.append(cls(rich, style))

    def code(self, content, language=""):
        self.record(content, "code")
        self.code_count += 1
        self.story.append(CodeBox(content, language))

    def table(self, rows, available=WIDTH):
        count = len(rows[0])
        widths = [available/count] * count
        if count == 2:
            widths = [available*0.37, available*0.63]
        elif count == 3:
            widths = [available*0.27, available*0.33, available*0.40]
        data=[]
        for index,row in enumerate(rows):
            cells=[]
            for cell in row:
                rich, plain = inline(MD.parseInline(cell)[0].children)
                self.record(plain, "cell")
                cells.append(Paragraph(rich, CELL_HEAD if index == 0 else CELL))
            data.append(cells)
        result=Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
        result.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#EEF2F5")),
            ("VALIGN",(0,0),(-1,-1),"TOP"),
            ("LEFTPADDING",(0,0),(-1,-1),8),
            ("RIGHTPADDING",(0,0),(-1,-1),8),
            ("TOPPADDING",(0,0),(-1,-1),7),
            ("BOTTOMPADDING",(0,0),(-1,-1),7),
            ("LINEBELOW",(0,0),(-1,-1),0.45,colors.HexColor("#D0D7DE")),
        ]))
        self.story.extend([result,Spacer(1,11)])
        self.table_count += 1

    def quoted_text(self, text):
        """Render decoded visible text without editing its words or order."""
        self.story.append(Indenter(left=13))
        lines=text.splitlines()
        index=0
        while index<len(lines):
            line=lines[index]
            if not line.strip():
                index+=1
                continue
            if line == "text" and index+1<len(lines) and lines[index+1].startswith(("PASS", "All sent")):
                block=[]
                index+=1
                while index<len(lines) and lines[index].strip():
                    block.append(lines[index])
                    index+=1
                self.code("\n".join(block),"text")
                # The 'text' language indicator is retained as the code-box header.
                continue
            if line.startswith(".\\echo_client.cmd"):
                self.code(line,"powershell")
            elif line == "Περίπτωση" and index+13<len(lines) and lines[index+1] == "Τι ελέγχει":
                cells=lines[index:index+14]
                self.table([cells[n:n+2] for n in range(0,14,2)],WIDTH-13)
                index+=14
                continue
            else:
                numbered = bool(re.match(r"^\d+\.\s",line))
                self.paragraph(line,QUOTE_HEADING if numbered else QUOTE,quote=True)
            index+=1
        self.story.append(Indenter(left=-13))

    def citation(self, index):
        citation=self.citations[index]
        self.quote_count+=1
        href=escape(citation["url"],{'"':'&quot;'})
        self.story.append(Paragraph('<link href="{}">Assistant quote</link>'.format(href),QUOTE_LABEL))
        self.quoted_text(citation["text"])
        if citation["comment"]:
            self.paragraph(citation["comment"],QUESTION)

    def render(self, source):
        def replace(match):
            params=parse_qs(urlparse(match.group(1)).query,keep_blank_values=True)
            self.citations.append({"url":match.group(1),"text":params.get("text",[""])[0],
                                   "comment":params.get("comment",[""])[0]})
            return "\n\nCHATCITATION{}\n\n".format(len(self.citations)-1)
        expanded=QUOTE_RE.sub(replace,source)
        # A timestamp exported immediately above a message is UI metadata,
        # not a soft line break inside that message.
        expanded=re.sub(r"(?m)^((?:\d{1,2}/\d{1,2}\s+)?\d{1,2}:\d{2}\s+[AP]M)$",
                        r"\n\n\1\n\n",expanded)
        tokens=MD.parse(expanded)
        index=0
        lists=[]
        blockquote_depth=0
        while index<len(tokens):
            token=tokens[index]
            kind=token.type
            if kind in ("bullet_list_open","ordered_list_open"):
                lists.append({"ordered":kind=="ordered_list_open",
                              "number":int(token.attrGet("start") or 1),"first":False})
            elif kind in ("bullet_list_close","ordered_list_close"):
                lists.pop()
                self.story.append(Spacer(1,3))
            elif kind=="list_item_open":
                if lists:
                    lists[-1]["first"]=True
            elif kind=="list_item_close":
                if lists and lists[-1]["ordered"]:
                    lists[-1]["number"]+=1
            elif kind in ("paragraph_open","heading_open"):
                content=tokens[index+1]
                rich,plain=inline(content.children)
                citation=re.fullmatch(r"CHATCITATION(\d+)",plain)
                if citation:
                    self.citation(int(citation.group(1)))
                elif TIME_RE.fullmatch(plain.strip()):
                    self.record(plain,"timestamp")
                    self.story.append(Paragraph(rich,TIME))
                    self.timestamps+=1
                else:
                    is_question=(self.message_role == "user" or
                                 (self.message_role is None and (index==0
                                  or plain.startswith("θα μπορτούσα να τρέξω")
                                  or plain.startswith("Πρώτον τι είνιαι"))))
                    all_bold=(content.children and content.children[0].type=="strong_open"
                              and content.children[-1].type=="strong_close"
                              and len(plain)<180)
                    heading=kind=="heading_open" or (all_bold and re.match(r"^\d+\.",plain))
                    style=QUESTION if is_question else HEADING if heading else QUOTE if blockquote_depth else BODY
                    bullet=None
                    if lists:
                        style=ParagraphStyle("List",parent=BODY,leftIndent=18*len(lists),
                                             firstLineIndent=0,bulletIndent=18*(len(lists)-1),
                                             spaceAfter=5)
                        if lists[-1]["first"]:
                            bullet=str(lists[-1]["number"])+"." if lists[-1]["ordered"] else "•"
                            lists[-1]["first"]=False
                    self.record(plain,"question" if is_question else "paragraph")
                    if is_question:self.question_count+=1
                    cls=QuoteParagraph if blockquote_depth else Paragraph
                    self.story.append(cls(rich,style,bulletText=bullet))
                index+=2
            elif kind in ("fence","code_block"):
                self.code(token.content,token.info.strip().split()[0] if token.info.strip() else "")
            elif kind=="blockquote_open":
                self.story.append(Indenter(left=15))
                blockquote_depth+=1
            elif kind=="blockquote_close":
                self.story.append(Indenter(left=-15))
                blockquote_depth-=1
            elif kind=="hr":
                self.story.append(Spacer(1,12))
            elif kind=="table_open":
                rows=[]
                row=None
                index+=1
                while tokens[index].type!="table_close":
                    if tokens[index].type=="tr_open":row=[]
                    elif tokens[index].type=="inline" and row is not None:row.append(tokens[index].content)
                    elif tokens[index].type=="tr_close":rows.append(row);row=None
                    index+=1
                self.table(rows)
            index+=1


def canonical(text):
    return re.sub(r"\s+","",text)


def validate(reader, units):
    text="\n".join(page.extract_text() for page in reader.pages)
    flat=canonical(text)
    position=0
    misses=[]
    for index,unit in enumerate(units):
        needle=canonical(unit["text"])
        if not needle:continue
        found=flat.find(needle,position)
        if found<0:
            misses.append({"index":index,"kind":unit["kind"],"text":unit["text"]})
        else:position=found+len(needle)
    return text,misses


def build():
    original=SOURCE.read_bytes()
    source=original.decode("utf-8-sig")
    renderer=Renderer()
    renderer.render(source)
    ChatDoc(DRAFT).build(renderer.story)
    reader=PdfReader(DRAFT)
    text,misses=validate(reader,renderer.units)
    # Keep the original, byte-for-byte export available inside the PDF.
    writer=PdfWriter()
    writer.append(reader)
    writer.add_attachment("pasted-text.txt",original)
    writer.add_metadata({"/Title":"Συνομιλία για TCP Echo Server — αυτούσιο κείμενο",
                         "/Subject":"Ίδιο κείμενο και σειρά με το συνημμένο, ερωτήσεις και χρωματιστός κώδικας"})
    with OUTPUT.open("wb") as stream:writer.write(stream)
    EXPECTED.write_text(json.dumps(renderer.units,ensure_ascii=False,indent=2),encoding="utf-8")
    report={"source_sha256":hashlib.sha256(original).hexdigest(),
            "source_bytes":len(original),"pages":len(reader.pages),
            "decoded_quotes":renderer.quote_count,"question_blocks":renderer.question_count,
            "code_boxes":renderer.code_count,"tables":renderer.table_count,
            "timestamps":renderer.timestamps,"ordered_content_units":len(renderer.units),
            "ordered_text_mismatches":misses,"original_txt_embedded":True,
            "source_ends_mid_sentence":source.endswith("από τον υπο"),
            "original_colors_present_in_source":False,"pdf_bytes":OUTPUT.stat().st_size}
    MANIFEST.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({key:value for key,value in report.items() if key!="ordered_text_mismatches"},ensure_ascii=True,indent=2))
    print("Ordered text mismatches:",len(misses))
    if misses:
        print(json.dumps(misses[:10],ensure_ascii=True,indent=2))
        raise SystemExit(1)


if __name__=="__main__":
    build()
