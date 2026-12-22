"""Generate the complete academic project report PDF matching the exact DSU template format.

Output: reports/Food_Waste_and_Price_Intelligence_Report.pdf
"""
from __future__ import annotations
from pathlib import Path
import math

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, TableStyle,
    Image, PageBreak, NextPageTemplate, Flowable
)
from reportlab.platypus.tableofcontents import TableOfContents

OUT_PDF = Path("reports/Food_Waste_and_Price_Intelligence_Report.pdf")
FIG_DIR = Path("reports/figures")
PAGE_W, PAGE_H = A4
BORDER_M = 28  # outer border margin from page edge
LEFT_M = 62
RIGHT_M = 62
TOP_M = 74
BOT_M = 68

REPORT_TITLE = (
    "Food Waste and Price Intelligence: An AI-Assisted Agricultural Market Analysis "
    "and Early Warning System"
)


def to_roman(n: int) -> str:
    vals = [(10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")]
    res = []
    for v, s in vals:
        while n >= v:
            res.append(s)
            n -= v
    return "".join(res)


def draw_dsu_emblem(c, cx: float, cy: float, r: float = 24):
    """Draw a crisp vector DSU circular seal/emblem."""
    c.saveState()
    # Outer gold ring
    c.setFillColor(colors.HexColor("#f5c400"))
    c.setStrokeColor(colors.HexColor("#1a3c6e"))
    c.setLineWidth(1.0)
    c.circle(cx, cy, r, stroke=1, fill=1)
    # Inner white circle
    c.setFillColor(colors.white)
    c.circle(cx, cy, r * 0.76, stroke=1, fill=1)
    # Central shield
    sw, sh = r * 0.84, r * 0.96
    x0, y0 = cx - sw / 2, cy - sh * 0.42
    p = c.beginPath()
    p.moveTo(x0, y0 + sh * 0.85)
    p.lineTo(x0 + sw, y0 + sh * 0.85)
    p.lineTo(x0 + sw, y0 + sh * 0.35)
    p.curveTo(x0 + sw, y0 + sh * 0.05, cx + sw * 0.15, y0, cx, y0 - sh * 0.06)
    p.curveTo(cx - sw * 0.15, y0, x0, y0 + sh * 0.05, x0, y0 + sh * 0.35)
    p.close()
    c.setFillColor(colors.HexColor("#0f4c81"))
    c.setStrokeColor(colors.HexColor("#f5c400"))
    c.setLineWidth(0.9)
    c.drawPath(p, stroke=1, fill=1)
    # Gold chevron inside shield
    p2 = c.beginPath()
    p2.moveTo(cx - sw * 0.34, cy + sh * 0.05)
    p2.lineTo(cx, cy + sh * 0.28)
    p2.lineTo(cx + sw * 0.34, cy + sh * 0.05)
    p2.lineTo(cx, cy - sh * 0.18)
    p2.close()
    c.setFillColor(colors.HexColor("#f5c400"))
    c.drawPath(p2, stroke=0, fill=1)
    # Top text arc label
    c.setFillColor(colors.HexColor("#1a3c6e"))
    c.setFont("Times-Bold", 4.2)
    c.drawCentredString(cx, cy + r * 0.81, "DAYANANDA SAGAR")
    c.drawCentredString(cx, cy - r * 0.90, "UNIVERSITY")
    c.restoreState()


def draw_dsu_header_logos(c):
    """Draw the top-left DSU logo and top-right School of Engineering logo."""
    y_logo = PAGE_H - 78
    # Left logo
    draw_dsu_emblem(c, LEFT_M + 18, y_logo, r=22)
    c.saveState()
    c.setFillColor(colors.HexColor("#1a3c6e"))
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(LEFT_M + 46, y_logo + 5, "DAYANANDA SAGAR")
    c.setFillColor(colors.HexColor("#1976d2"))
    c.setFont("Times-Bold", 12.5)
    c.drawString(LEFT_M + 46, y_logo - 10, "UNIVERSITY")

    # Right logo
    rx = PAGE_W - RIGHT_M - 155
    draw_dsu_emblem(c, rx + 18, y_logo, r=22)
    c.setFillColor(colors.HexColor("#222222"))
    c.setFont("Times-Bold", 12.0)
    c.drawString(rx + 46, y_logo + 4, "SCHOOL OF")
    c.setFillColor(colors.HexColor("#1976d2"))
    c.setFont("Times-Bold", 10.5)
    c.drawString(rx + 46, y_logo - 10, "ENGINEERING")
    c.restoreState()


def draw_page_border(c):
    c.saveState()
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.85)
    c.rect(BORDER_M, BORDER_M, PAGE_W - 2 * BORDER_M, PAGE_H - 2 * BORDER_M, stroke=1, fill=0)
    c.restoreState()


class HLine(Flowable):
    def __init__(self, width: float, thickness: float = 0.7, color=colors.black):
        super().__init__()
        self.width = width
        self.thickness = thickness
        self.color = color
        self.height = thickness + 4

    def draw(self):
        self.canv.saveState()
        self.canv.setStrokeColor(self.color)
        self.canv.setLineWidth(self.thickness)
        self.canv.line(0, 2, self.width, 2)
        self.canv.restoreState()


class DotLeaderRow(Flowable):
    """A single TOC entry with exact dot leaders and right-aligned page number."""
    def __init__(self, left_text: str, page_str: str, width: float, bold: bool = False, indent: float = 0, font_size: float = 10.5):
        super().__init__()
        self.left_text = left_text
        self.page_str = page_str
        self.width = width
        self.bold = bold
        self.indent = indent
        self.font_size = font_size
        self.height = font_size + 5.5

    def draw(self):
        c = self.canv
        c.saveState()
        font = "Times-Bold" if self.bold else "Times-Roman"
        c.setFont(font, self.font_size)
        x0 = self.indent
        c.drawString(x0, 3, self.left_text)
        c.drawRightString(self.width, 3, self.page_str)

        if not self.bold or self.indent > 0 or True:
            lw = c.stringWidth(self.left_text, font, self.font_size)
            rw = c.stringWidth(self.page_str, font, self.font_size)
            dot_start = x0 + lw + 6
            dot_end = self.width - rw - 6
            if dot_end > dot_start + 8:
                c.setFont("Times-Roman", self.font_size)
                # Draw evenly spaced dots
                step = 5.5
                x = math.ceil(dot_start / step) * step
                while x < dot_end:
                    c.drawString(x, 3, ".")
                    x += step
        c.restoreState()


class ReportDocTemplate(BaseDocTemplate):
    def __init__(self, filename: str, **kwargs):
        super().__init__(filename, **kwargs)
        self.arabic_start_page = None
        self.toc_entries = []      # (level, title, page_label)
        self.fig_entries = []      # (fig_num, caption, page_label)
        self.tbl_entries = []      # (tbl_num, caption, page_label)
        self._pass_num = 0

        text_w = PAGE_W - LEFT_M - RIGHT_M
        frame_front_plain = Frame(LEFT_M, BOT_M, text_w, PAGE_H - TOP_M - BOT_M, id="front_plain")
        frame_front_roman = Frame(LEFT_M, BOT_M, text_w, PAGE_H - TOP_M - BOT_M, id="front_roman")
        frame_body = Frame(LEFT_M, BOT_M, text_w, PAGE_H - TOP_M - BOT_M, id="body")

        self.addPageTemplates([
            PageTemplate(id="FrontPlain", frames=[frame_front_plain], onPage=self._on_front_plain),
            PageTemplate(id="FrontRoman", frames=[frame_front_roman], onPage=self._on_front_roman),
            PageTemplate(id="Body", frames=[frame_body], onPage=self._on_body),
        ])

    def handle_documentBegin(self):
        super().handle_documentBegin()
        self._pass_num += 1
        self._captured_toc = []
        self._captured_figs = []
        self._captured_tbls = []
        self.arabic_start_page = None

    def _current_page_label(self) -> str:
        p = self.page
        if self.pageTemplate.id == "FrontPlain":
            return ""
        if self.pageTemplate.id == "FrontRoman":
            # Page 4 is Acknowledgement -> i (p - 3)
            return to_roman(max(1, p - 3))
        if self.arabic_start_page is None:
            self.arabic_start_page = p
        return str(p - self.arabic_start_page + 1)

    def _on_front_plain(self, canvas, doc):
        draw_page_border(canvas)
        if doc.page in (1, 2, 3):
            draw_dsu_header_logos(canvas)

    def _on_front_roman(self, canvas, doc):
        draw_page_border(canvas)
        lbl = to_roman(max(1, doc.page - 3))
        canvas.saveState()
        canvas.setFont("Times-Roman", 10)
        canvas.drawCentredString(PAGE_W / 2, 40, lbl)
        canvas.restoreState()

    def _on_body(self, canvas, doc):
        draw_page_border(canvas)
        if self.arabic_start_page is None:
            self.arabic_start_page = doc.page
        pnum = doc.page - self.arabic_start_page + 1

        canvas.saveState()
        # Running header (skip on chapter start pages? In sample PDF, chapter start pages skip header, continuation pages show header! Let's check: page 11 Chapter 1 has no top header, page 12 has top header! Both have bottom footer!)
        is_chap_start = getattr(self, "_is_chapter_start_page", False)
        if not is_chap_start:
            canvas.setFont("Times-Roman", 8.8)
            canvas.drawCentredString(PAGE_W / 2, PAGE_H - 47,
                                     "Food Waste and Price Intelligence: An AI-Assisted Agricultural Market Analysis and")
            canvas.drawCentredString(PAGE_W / 2, PAGE_H - 57,
                                     "Early Warning System")
            canvas.setLineWidth(0.55)
            canvas.line(LEFT_M, PAGE_H - 63, PAGE_W - RIGHT_M, PAGE_H - 63)

        # Running footer on ALL body pages
        canvas.setLineWidth(0.55)
        canvas.line(LEFT_M, 54, PAGE_W - RIGHT_M, 54)
        canvas.setFont("Times-Roman", 9.5)
        canvas.drawString(LEFT_M, 41, "Department of Computer Science and Technology")
        canvas.drawRightString(PAGE_W - RIGHT_M, 41, str(pnum))
        canvas.restoreState()
        self._is_chapter_start_page = False

    def afterFlowable(self, flowable):
        if hasattr(flowable, "_toc_meta"):
            lvl, title = flowable._toc_meta
            if lvl == 0 and title.startswith("Chapter "):
                self._is_chapter_start_page = True
            lbl = self._current_page_label()
            self._captured_toc.append((lvl, title, lbl))
        if hasattr(flowable, "_fig_meta"):
            num, cap = flowable._fig_meta
            self._captured_figs.append((num, cap, self._current_page_label()))
        if hasattr(flowable, "_tbl_meta"):
            num, cap = flowable._tbl_meta
            self._captured_tbls.append((num, cap, self._current_page_label()))


def make_styles():
    base = getSampleStyleSheet()
    s = {}
    s["Body"] = ParagraphStyle("Body", parent=base["Normal"], fontName="Times-Roman", fontSize=10.8,
                               leading=15.5, alignment=TA_JUSTIFY, spaceAfter=7)
    s["BodyLeft"] = ParagraphStyle("BodyLeft", parent=s["Body"], alignment=TA_LEFT)
    s["Bullet"] = ParagraphStyle("Bullet", parent=s["Body"], leftIndent=18, firstLineIndent=-10, spaceAfter=5)
    s["NumItem"] = ParagraphStyle("NumItem", parent=s["Body"], leftIndent=18, firstLineIndent=-14, spaceAfter=5)
    s["CenterBold"] = ParagraphStyle("CenterBold", fontName="Times-Bold", fontSize=13, leading=17,
                                     alignment=TA_CENTER, spaceAfter=6)
    s["CenterSub"] = ParagraphStyle("CenterSub", fontName="Times-Roman", fontSize=10.5, leading=14,
                                    alignment=TA_CENTER, spaceAfter=6)
    s["CoverTitle"] = ParagraphStyle("CoverTitle", fontName="Times-Bold", fontSize=15, leading=20,
                                     alignment=TA_CENTER, spaceAfter=12)
    s["CourseTitle"] = ParagraphStyle("CourseTitle", fontName="Times-Bold", fontSize=13.5, leading=18,
                                      alignment=TA_CENTER, spaceAfter=14)
    s["SectionHead"] = ParagraphStyle("SectionHead", fontName="Times-Bold", fontSize=15.5, leading=20,
                                      alignment=TA_CENTER, spaceBefore=4, spaceAfter=14)
    s["ChapLabel"] = ParagraphStyle("ChapLabel", fontName="Times-Bold", fontSize=16, leading=20,
                                    alignment=TA_LEFT, spaceBefore=6, spaceAfter=10)
    s["ChapTitle"] = ParagraphStyle("ChapTitle", fontName="Times-Bold", fontSize=16, leading=21,
                                    alignment=TA_CENTER, spaceBefore=4, spaceAfter=18)
    s["H1"] = ParagraphStyle("H1", fontName="Times-Bold", fontSize=12.5, leading=16.5,
                             alignment=TA_LEFT, spaceBefore=12, spaceAfter=6)
    s["H2"] = ParagraphStyle("H2", fontName="Times-Bold", fontSize=11.2, leading=15,
                             alignment=TA_LEFT, spaceBefore=9, spaceAfter=4)
    s["Caption"] = ParagraphStyle("Caption", fontName="Times-Bold", fontSize=10.2, leading=13.5,
                                  alignment=TA_CENTER, spaceBefore=4, spaceAfter=8)
    s["TableCap"] = ParagraphStyle("TableCap", fontName="Times-Bold", fontSize=10.2, leading=13.5,
                                   alignment=TA_CENTER, spaceBefore=8, spaceAfter=5)
    s["Equation"] = ParagraphStyle("Equation", fontName="Times-Italic", fontSize=10.5, leading=14,
                                   alignment=TA_CENTER, spaceBefore=5, spaceAfter=6)
    s["Code"] = ParagraphStyle("Code", fontName="Courier", fontSize=8.6, leading=11.5,
                               leftIndent=12, spaceAfter=3)
    s["TableCell"] = ParagraphStyle("TableCell", fontName="Times-Roman", fontSize=9.0, leading=12.0, alignment=TA_LEFT)
    s["TableHead"] = ParagraphStyle("TableHead", fontName="Times-Bold", fontSize=9.2, leading=12.2, alignment=TA_LEFT)
    s["Bib"] = ParagraphStyle("Bib", parent=s["Body"], leftIndent=24, firstLineIndent=-24, fontSize=10.0, leading=14.0, spaceAfter=6)
    return s


def p_code(text: str) -> str:
    """Convert `code` spans to Courier font."""
    import re
    return re.sub(r"`([^`]+)`", r'<font name="Courier" size="9.5">\1</font>', text)


def make_table(data, col_widths, s, repeat_rows=1):
    wrapped = []
    for r_idx, row in enumerate(data):
        style = s["TableHead"] if r_idx == 0 else s["TableCell"]
        wrapped.append([Paragraph(str(cell), style) for cell in row])
    t = Table(wrapped, colWidths=col_widths, repeatRows=repeat_rows)
    t.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 1.0, colors.black),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.black),
        ("LINEBELOW", (0, -1), (-1, -1), 1.0, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def make_grid_table(data, col_widths, s):
    wrapped = []
    for r_idx, row in enumerate(data):
        style = s["TableHead"] if r_idx == 0 else s["TableCell"]
        wrapped.append([Paragraph(str(cell), style) for cell in row])
    t = Table(wrapped, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.6, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t


def toc_p(text: str, style, level: int, toc_title: str | None = None):
    p = Paragraph(text, style)
    p._toc_meta = (level, toc_title or text)
    return p


def fig_cap(num: str, text: str, s):
    p = Paragraph(f"<b>Figure {num}:</b> {text}", s["Caption"])
    p._fig_meta = (num, text)
    return p


def tbl_cap(num: str, text: str, s):
    p = Paragraph(f"<b>Table {num}:</b> {text}", s["TableCap"])
    p._tbl_meta = (num, text)
    return p


def build_story(s, toc_data=None, fig_data=None, tbl_data=None):
    w = PAGE_W - LEFT_M - RIGHT_M
    story = []

    # ==================== PAGE 1: COVER PAGE ====================
    story.append(Spacer(1, 56))
    story.append(Paragraph("DAYANANDA SAGAR UNIVERSITY", ParagraphStyle("C1", fontName="Times-Bold", fontSize=14.5, leading=19, alignment=TA_CENTER)))
    story.append(Paragraph("SCHOOL OF ENGINEERING", ParagraphStyle("C2", fontName="Times-Bold", fontSize=13, leading=17, alignment=TA_CENTER, spaceAfter=4)))
    story.append(Paragraph("Devarakaggalahalli, Harohalli, Kanakpura, South Bengaluru Dt, Bengaluru - 562112",
                           ParagraphStyle("C3", fontName="Times-Roman", fontSize=9.5, leading=13, alignment=TA_CENTER, spaceAfter=24)))

    story.append(Paragraph("INTRODUCTION TO DATA VISUALIZATION (23CT4706)", s["CourseTitle"]))
    story.append(Spacer(1, 10))
    story.append(Paragraph(REPORT_TITLE, s["CoverTitle"]))
    story.append(Spacer(1, 22))

    story.append(Paragraph("<b>Submitted By</b>", ParagraphStyle("SB", fontName="Times-Bold", fontSize=12.5, alignment=TA_CENTER, spaceAfter=10)))
    sub_tbl = Table([
        [Paragraph("SNEHA K", ParagraphStyle("SN", fontName="Times-Roman", fontSize=11.5, alignment=TA_LEFT)),
         Paragraph("ENG23CT0020", ParagraphStyle("SU", fontName="Times-Roman", fontSize=11.5, alignment=TA_RIGHT))]
    ], colWidths=[150, 120])
    sub_tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story.append(sub_tbl)
    story.append(Spacer(1, 28))

    story.append(Paragraph("<b>Under the Supervision of</b>", ParagraphStyle("US", fontName="Times-Bold", fontSize=12.5, alignment=TA_CENTER, spaceAfter=10)))
    story.append(Paragraph("<b>Prof. SAYED FAIZAN QASER</b>", ParagraphStyle("GN", fontName="Times-Bold", fontSize=11.5, alignment=TA_CENTER, spaceAfter=3)))
    story.append(Paragraph("Assistant Professor", s["CenterSub"]))
    story.append(Paragraph("Department of Computer Science and Technology", s["CenterSub"]))
    story.append(Paragraph("Dayananda Sagar University", s["CenterSub"]))
    story.append(Spacer(1, 34))

    story.append(Paragraph("<b>DEPARTMENT OF COMPUTER SCIENCE AND TECHNOLOGY</b>", ParagraphStyle("D1", fontName="Times-Bold", fontSize=11.2, leading=15, alignment=TA_CENTER, spaceAfter=3)))
    story.append(Paragraph("<b>SCHOOL OF ENGINEERING</b>", ParagraphStyle("D2", fontName="Times-Bold", fontSize=11.2, leading=15, alignment=TA_CENTER, spaceAfter=3)))
    story.append(Paragraph("<b>DAYANANDA SAGAR UNIVERSITY</b>", ParagraphStyle("D3", fontName="Times-Bold", fontSize=11.2, leading=15, alignment=TA_CENTER, spaceAfter=14)))
    story.append(Paragraph("<b>(2026-2027)</b>", ParagraphStyle("DY", fontName="Times-Bold", fontSize=11.2, alignment=TA_CENTER)))

    # ==================== PAGE 2: CERTIFICATE ====================
    story.append(PageBreak())
    story.append(Spacer(1, 56))
    story.append(Paragraph("DAYANANDA SAGAR UNIVERSITY", ParagraphStyle("C1b", fontName="Times-Bold", fontSize=14.5, leading=19, alignment=TA_CENTER)))
    story.append(Paragraph("SCHOOL OF ENGINEERING", ParagraphStyle("C2b", fontName="Times-Bold", fontSize=13, leading=17, alignment=TA_CENTER, spaceAfter=4)))
    story.append(Paragraph("Devarakaggalahalli, Harohalli, Kanakpura, South Bengaluru Dt., Bengaluru - 562112",
                           ParagraphStyle("C3b", fontName="Times-Roman", fontSize=9.5, leading=13, alignment=TA_CENTER, spaceAfter=26)))
    story.append(Paragraph("CERTIFICATE", s["SectionHead"]))
    story.append(Spacer(1, 10))
    story.append(Paragraph(
        f"This is to certify that the work titled “{REPORT_TITLE}” is carried out by "
        "<b>Sneha K (ENG23CT0020)</b>, a bonafide student of Bachelor of Technology in Computer Science "
        "and Technology at the School of Engineering, Dayananda Sagar University, Bengaluru, in partial "
        "fulfillment for the course <b>Introduction to Data Visualization (23CT4706)</b> during the academic year 2026–2027.",
        s["Body"]
    ))
    story.append(Spacer(1, 54))
    sig_tbl = Table([
        [Paragraph("<b>Prof. Sayed Faizan Qaser</b><br/>Assistant Professor,<br/>Dept. of CST,<br/>School of Engineering,<br/>Dayananda Sagar University.",
                   ParagraphStyle("SL", fontName="Times-Roman", fontSize=10.5, leading=15, alignment=TA_CENTER)),
         Paragraph("<b>Dr. M Shahina Parveen</b><br/>Professor &amp; Chairperson,<br/>Dept. of CST,<br/>School of Engineering,<br/>Dayananda Sagar University.",
                   ParagraphStyle("SR", fontName="Times-Roman", fontSize=10.5, leading=15, alignment=TA_CENTER))]
    ], colWidths=[w / 2, w / 2])
    story.append(sig_tbl)
    story.append(Spacer(1, 54))
    story.append(Paragraph("<b>Date: 10-12-2026</b>", s["BodyLeft"]))

    # ==================== PAGE 3: DECLARATION ====================
    story.append(PageBreak())
    story.append(Spacer(1, 56))
    story.append(Paragraph("DAYANANDA SAGAR UNIVERSITY", ParagraphStyle("C1c", fontName="Times-Bold", fontSize=14.5, leading=19, alignment=TA_CENTER)))
    story.append(Paragraph("SCHOOL OF ENGINEERING", ParagraphStyle("C2c", fontName="Times-Bold", fontSize=13, leading=17, alignment=TA_CENTER, spaceAfter=4)))
    story.append(Paragraph("Devarakaggalahalli, Harohalli, Kanakpura, South Bengaluru Dt., Bengaluru - 562112",
                           ParagraphStyle("C3c", fontName="Times-Roman", fontSize=9.5, leading=13, alignment=TA_CENTER, spaceAfter=26)))
    story.append(Paragraph("DECLARATION", s["SectionHead"]))
    story.append(Spacer(1, 10))
    story.append(Paragraph(
        "I, the undersigned student of the seventh semester B.Tech in Computer Science and Technology, "
        "School of Engineering, Dayananda Sagar University: <b>Sneha K (ENG23CT0020)</b>, hereby declare "
        f"that the project titled “{REPORT_TITLE}” has been carried out by me and submitted in partial "
        "fulfillment for the course <b>Introduction to Data Visualization (23CT4706)</b> during the academic year 2026–2027.",
        s["Body"]
    ))
    story.append(Spacer(1, 24))
    dec_tbl = Table([
        [Paragraph("SNEHA K", ParagraphStyle("DL", fontName="Times-Roman", fontSize=11, alignment=TA_LEFT)),
         Paragraph("ENG23CT0020", ParagraphStyle("DR", fontName="Times-Roman", fontSize=11, alignment=TA_LEFT))]
    ], colWidths=[160, 150])
    story.append(dec_tbl)
    story.append(Spacer(1, 44))
    story.append(Paragraph("<b>Place:</b> Bengaluru", s["BodyLeft"]))
    story.append(Paragraph("<b>Date:</b> 10-12-2026", s["BodyLeft"]))

    # ==================== FRONT ROMAN: ACKNOWLEDGEMENT ====================
    story.append(NextPageTemplate("FrontRoman"))
    story.append(PageBreak())
    story.append(toc_p("ACKNOWLEDGEMENT", s["SectionHead"], 0, "ACKNOWLEDGEMENT"))
    story.append(Paragraph(
        "It is a great pleasure for me to acknowledge the assistance and support of many individuals "
        "who have been responsible for the successful completion of this project work.", s["Body"]))
    story.append(Paragraph(
        "First, I take this opportunity to express my sincere gratitude to School of Engineering &amp; "
        "Technology, Dayananda Sagar University for providing me with a great opportunity to pursue my "
        "Bachelor's degree in this institution.", s["Body"]))
    story.append(Paragraph(
        "I would like to thank <b>Dr. Udaya Kumar Reddy K. R</b>, Dean, School of Engineering &amp; "
        "Technology, Dayananda Sagar University for his constant encouragement and expert advice. It "
        "is a matter of immense pleasure to express my sincere thanks to <b>Dr. M Shahina Parveen</b>, "
        "Department Chairperson, Computer Science and Technology, Dayananda Sagar University, for "
        "providing the right academic guidance that made this task possible.", s["Body"]))
    story.append(Paragraph(
        "I would like to thank my guide <b>Prof. Sayed Faizan Qaser</b>, Assistant Professor, Dept. of "
        "Computer Science and Technology, School of Engineering, Dayananda Sagar University, for sparing "
        "his valuable time to extend help in every step of this project work, which paved the way for smooth "
        "progress and the fruitful culmination of the project.", s["Body"]))
    story.append(Paragraph(
        "I am also grateful to my family and friends who provided me with every requirement throughout "
        "the course. I would like to thank one and all who directly or indirectly helped me with this project work.", s["Body"]))

    # ==================== ABSTRACT ====================
    story.append(PageBreak())
    story.append(toc_p("ABSTRACT", s["SectionHead"], 0, "ABSTRACT"))
    story.append(Paragraph(
        "Perishable agricultural commodities such as tomato, onion, potato, cabbage, carrot, beans, and green chilli "
        "frequently experience severe supply gluts across Indian Agricultural Produce Market Committee (APMC) mandis. "
        "During peak harvest windows or transport bottlenecks, sudden arrival surges trigger abrupt modal price crashes, "
        "forcing farmers to dump unsold produce or leave crops unharvested. Conventional agricultural price dashboards "
        "merely display historical prices retrospectively; they rarely quantify cross-market volatility, correlate "
        "weather anomalies with price shocks, or issue transparent early warnings before a surplus escalates into food waste.",
        s["Body"]
    ))
    story.append(Paragraph(
        "This project presents <b>Food Waste and Price Intelligence</b>, an AI-assisted agricultural market analysis, "
        "interactive data visualization, and early-warning system tailored for Karnataka's APMC markets. The system "
        "ingests multi-year daily price and arrival records (182,448 daily observations spanning January 2015 to November "
        "2026 across six major Karnataka mandis and seven perishable crops) alongside 134,447 district-level daily "
        "rainfall records. A rigorous preprocessing pipeline standardizes market and commodity aliases, imputes missing "
        "modal prices conservatively from min–max midpoints, and flags statistical price outliers via a 31-day rolling "
        "Median Absolute Deviation (MAD) filter without silent deletion.",
        s["Body"]
    ))
    story.append(Paragraph(
        "To identify surplus risk before severe wastage occurs, the system combines multivariate anomaly detection "
        "(Isolation Forest at 3% contamination) with a transparent five-component weighted Surplus-Risk Score incorporating "
        "seasonally adjusted arrival anomalies, 14-day price declines relative to 90-day medians, 30-day log-return "
        "volatility percentiles, historical seasonal decline probabilities, and 14-day district rainfall z-scores. "
        "Chronological back-testing across 180,000+ series days confirms that High-risk alerts precede average forward "
        "14-day price drops of −40.30% and arrival surges of 1.14× seasonal normal. Furthermore, a comparative forecasting "
        "engine benchmarks Holt-Winters Exponential Smoothing and recursive Gradient Boosting against Naive and Seasonal-Naive "
        "baselines on a 30-day chronological hold-out, achieving up to 44.32% MAE skill improvement on Potato and 12.89% on "
        "Tomato, all delivered through a 9-page interactive Streamlit and Plotly visualization dashboard.",
        s["Body"]
    ))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "<b>Index Terms—</b>agricultural market intelligence, food waste early warning, data visualization, AGMARKNET, "
        "Isolation Forest, surplus risk scoring, Holt-Winters ETS, Gradient Boosting, Streamlit, Plotly.",
        s["Body"]
    ))

    # ==================== TABLE OF CONTENTS ====================
    story.append(PageBreak())
    story.append(Paragraph("Contents", s["SectionHead"]))
    if toc_data:
        for lvl, title, plbl in toc_data:
            if lvl == 0:
                story.append(Spacer(1, 3))
                story.append(DotLeaderRow(title, plbl, w, bold=True, indent=0, font_size=10.5))
            elif lvl == 1:
                story.append(DotLeaderRow(title, plbl, w, bold=False, indent=14, font_size=10.0))
            else:
                story.append(DotLeaderRow(title, plbl, w, bold=False, indent=28, font_size=9.5))
    else:
        story.append(Paragraph("Table of Contents will be populated on second pass.", s["Body"]))

    # ==================== LIST OF FIGURES ====================
    story.append(PageBreak())
    story.append(toc_p("List of Figures", s["SectionHead"], 0, "List of Figures"))
    lof_rows = [["Figure Number", "Figure Name", "Page Number"]]
    if fig_data:
        for num, cap, plbl in fig_data:
            lof_rows.append([num, cap, plbl])
    else:
        lof_rows.append(["3.1", "Placeholder", "1"])
    story.append(make_grid_table(lof_rows, [75, w - 145, 70], s))

    # ==================== LIST OF TABLES ====================
    story.append(PageBreak())
    story.append(toc_p("List of Tables", s["SectionHead"], 0, "List of Tables"))
    lot_rows = [["Table Number", "Table Name", "Page Number"]]
    if tbl_data:
        for num, cap, plbl in tbl_data:
            lot_rows.append([num, cap, plbl])
    else:
        lot_rows.append(["1.1", "Placeholder", "1"])
    story.append(make_grid_table(lot_rows, [75, w - 145, 70], s))

    # ==================== CHAPTER 1: INTRODUCTION ====================
    story.append(NextPageTemplate("Body"))
    story.append(PageBreak())
    story.append(toc_p("CHAPTER 1", s["ChapLabel"], 0, "Chapter 1: INTRODUCTION"))
    story.append(Paragraph("INTRODUCTION", s["ChapTitle"]))

    story.append(toc_p("1.1 Background of the Study", s["H1"], 1))
    story.append(Paragraph(
        "India is the world's second-largest producer of fruits and vegetables, yet post-harvest losses in perishable "
        "horticultural supply chains remain a critical economic and sustainability challenge. According to national "
        "agricultural market studies, between 15% and 25% of fresh vegetables—particularly tomato, onion, potato, "
        "cabbage, and leafy greens—suffer spoilage, distress dumping, or quality degradation between farm-gate harvest "
        "and retail consumption. In Karnataka, major Agricultural Produce Market Committee (APMC) mandis such as "
        "Bengaluru, Kolar, Chikkaballapur, Mysuru, Hubballi, and Belagavi serve as primary price-discovery and "
        "redistribution hubs for millions of smallholder farmers.", s["Body"]
    ))
    story.append(Paragraph(
        "Wholesale agricultural prices in these mandis are governed by the interplay of daily arrival volumes, regional "
        "monsoon rainfall, storage shelf-life, and seasonal crop calendars. When favorable weather or synchronized planting "
        "triggers a sudden surge in mandi arrivals, wholesale modal prices collapse rapidly below harvesting and "
        "transportation costs. Without timely market intelligence, farmers continue shipping produce into oversupplied "
        "mandis, resulting in localized gluts and avoidable food waste.", s["Body"]
    ))

    story.append(toc_p("1.2 Agricultural Supply Gluts and Price Volatility in Karnataka", s["H1"], 1))
    story.append(Paragraph(
        "Perishable crops exhibit sharp asymmetries in price elasticity and storage durability. Unlike cereal grains "
        "(rice, wheat, maize) that can be warehoused for months, fresh vegetables deteriorate within days under ambient "
        "tropical temperatures. Table 1.1 summarizes the perishability, price volatility, and glut vulnerability "
        "characteristics of the seven key Karnataka commodities analyzed in this study.", s["Body"]
    ))
    story.append(tbl_cap("1.1", "Perishability and market volatility profile of key Karnataka commodities", s))
    story.append(make_table([
        ["Commodity", "Shelf-Life Band", "Primary Karnataka Hubs", "Primary Glut & Volatility Drivers"],
        ["Tomato", "3–7 days (Ultra-perishable)", "Kolar, Chikkaballapur, Bengaluru", "Synchronized harvest surges, monsoon rot, extreme CV (~67.6%)."],
        ["Onion", "30–90 days (Semi-perishable)", "Hubballi, Belagavi, Bengaluru", "Rabi/Kharif transition gaps, export policy shifts, monsoon damage."],
        ["Potato", "60–120 days (Cold-storable)", "Hassan, Belagavi, Bengaluru", "Cold-storage release cycles, transport bottlenecks."],
        ["Cabbage", "7–14 days (Perishable)", "Belagavi, Bengaluru, Kolar", "Winter overproduction, rapid head splitting in high humidity."],
        ["Carrot", "14–30 days (Moderate)", "Bengaluru, Chikkaballapur", "Soil moisture spikes, regional demand-supply mismatches."],
        ["Beans", "3–5 days (Ultra-perishable)", "Bengaluru, Kolar, Mysuru", "High labor harvest sensitivity, heatwave pod drop."],
        ["Green Chilli", "5–10 days (Perishable)", "Hubballi, Mysuru, Bengaluru", "Unseasonal rainfall spoilage, localized mandi bottlenecks."]
    ], [78, 105, 115, w - 298], s))

    story.append(toc_p("1.3 Data Visualization and Early-Warning Constraints", s["H1"], 1))
    story.append(Paragraph(
        "Existing government portals such as AGMARKNET and data.gov.in publish valuable daily mandi price and arrival "
        "tables, but they suffer from three structural limitations for decision-making:", s["Body"]
    ))
    story.append(Paragraph("1. <b>Fragmented Raw Formats:</b> Daily reports are distributed as unstandardized CSV/HTML-XLS exports with inconsistent market spellings (e.g., <i>Bangalore</i> vs. <i>Bengaluru</i>, <i>Hubli</i> vs. <i>Hubballi</i>) and missing arrival fields.", s["NumItem"]))
    story.append(Paragraph("2. <b>Retrospective Reporting Bias:</b> Conventional dashboards visualize raw past prices without normalizing for calendar-month seasonality or computing forward risk indicators.", s["NumItem"]))
    story.append(Paragraph("3. <b>Absence of Multi-Signal Correlation:</b> Price, arrival volume, and district rainfall datasets reside in separate silos, preventing traders and policymakers from seeing compound surplus triggers.", s["NumItem"]))

    story.append(toc_p("1.4 Problem Statement", s["H1"], 1))
    story.append(Paragraph(
        "Perishable vegetables regularly undergo severe market gluts where daily arrivals spike above seasonal norms, "
        "modal prices crash, and surplus produce is wasted or abandoned. Existing agricultural price dashboards show "
        "<i>what</i> happened historically, but fail to warn <i>where and when</i> a potential surplus is building, "
        "quantify cross-market price instability, or benchmark predictive price forecasts against transparent statistical "
        "baselines. There is a clear need for an integrated, interactive data visualization and AI-assisted early-warning "
        "system that transforms raw mandi and weather feeds into actionable surplus-risk intelligence.", s["Body"]
    ))

    story.append(toc_p("1.5 Motivation", s["H1"], 1))
    story.append(Paragraph(
        "Reducing post-harvest food waste aligns directly with United Nations Sustainable Development Goal 12.3 "
        "(halving per-capita global food waste by 2030) and strengthens farmer livelihoods. Advances in open-source "
        "scientific Python libraries (Pandas, Scikit-Learn, Statsmodels) and interactive visualization frameworks "
        "(Streamlit, Plotly) now make it possible to combine econometric seasonality models, unsupervised anomaly "
        "detection, and gradient-boosted time-series forecasting inside a single accessible web application.", s["Body"]
    ))

    story.append(toc_p("1.6 Objectives", s["H1"], 1))
    story.append(Paragraph(
        "The overarching objective of this project is to design, implement, and evaluate an interactive data "
        "visualization and early-warning platform for agricultural market intelligence. The specific technical objectives are:", s["Body"]
    ))
    story.append(Paragraph("1. <b>Agricultural Market Analysis:</b> Build an automated ingestion and cleaning pipeline for AGMARKNET/data.gov.in prices, arrivals, and Karnataka district rainfall, visualizing multi-year trends, volatility, and spatial price spreads.", s["NumItem"]))
    story.append(Paragraph("2. <b>Potential Surplus Risk Identification:</b> Formulate a transparent, user-configurable 5-component Surplus-Risk Score alongside multivariate Isolation Forest anomaly detection to flag emerging gluts.", s["NumItem"]))
    story.append(Paragraph("3. <b>Predictive Market Intelligence:</b> Implement 7- and 30-day price forecasting models (Holt-Winters ETS and recursive Gradient Boosting) benchmarked chronologically against Naive and Seasonal-Naive baselines.", s["NumItem"]))
    story.append(Paragraph("4. <b>Interactive Decision Support:</b> Deliver a 9-page Streamlit dashboard with dynamic commodity, market, date-range, and risk-weight controls plus exportable CSV and Markdown insights.", s["NumItem"]))

    story.append(toc_p("1.7 Applications", s["H1"], 1))
    story.append(Paragraph("• <b>Farmers &amp; Producer Organizations (FPOs):</b> Identify higher-paying nearby APMC mandis (spatial arbitrage) and avoid shipping perishable loads into oversupplied markets.", s["Bullet"]))
    story.append(Paragraph("• <b>Cold-Storage &amp; Processing Units:</b> Receive early surplus alerts to procure low-cost raw tomatoes, onions, and potatoes for dehydration, puree, or cold-chain storage.", s["Bullet"]))
    story.append(Paragraph("• <b>Agricultural Policymakers &amp; APMC Boards:</b> Monitor district-level volatility, monsoon disruption weeks, and price-crash risks to trigger Market Intervention Schemes (MIS).", s["Bullet"]))
    story.append(Paragraph("• <b>Food Redistribution NGOs:</b> Target surplus-prone mandis proactively to rescue edible produce before spoilage.", s["Bullet"]))

    # ==================== CHAPTER 2: LITERATURE SURVEY ====================
    story.append(PageBreak())
    story.append(toc_p("CHAPTER 2", s["ChapLabel"], 0, "Chapter 2: LITERATURE SURVEY"))
    story.append(Paragraph("LITERATURE SURVEY", s["ChapTitle"]))

    story.append(toc_p("2.1 Overview of Agricultural Market Analytics and Price Forecasting", s["H1"], 1))
    story.append(Paragraph(
        "Agricultural commodity price analysis has evolved from classical econometric time-series modeling (ARIMA, "
        "seasonal decomposition, and fixed-effects panel regressions) toward machine learning and deep learning "
        "architectures capable of capturing non-linear supply-demand dynamics. Simultaneously, food-supply-chain "
        "research has highlighted the link between wholesale price volatility, arrival gluts, and post-harvest waste. "
        "This chapter surveys key contemporary studies in agricultural price volatility, deep learning forecasting, "
        "anomaly detection, and interactive market visualization.", s["Body"]
    ))

    story.append(toc_p("2.2 Thematic Synthesis of Literature", s["H1"], 1))
    story.append(toc_p("2.2.1 Econometric Volatility, Seasonality, and Weather Coupling", s["H2"], 2))
    story.append(Paragraph(
        "<b>Yeasin et al. (2024)</b> [1] investigated price volatility and seasonal patterns across major Indian "
        "agricultural commodities from 2010 to 2022 using fixed-effects panel models incorporating market arrivals and "
        "monsoon rainfall. Their empirical findings confirmed strong inverse elasticity between arrival surges and modal "
        "prices, as well as significant lagged rainfall effects on perishable vegetable supply. However, the study "
        "remained strictly retrospective and did not translate econometric coefficients into a real-time early-warning dashboard.", s["Body"]
    ))

    story.append(toc_p("2.2.2 Machine Learning and Deep Learning Price Forecasting", s["H2"], 2))
    story.append(Paragraph(
        "<b>Manogna et al. (2025)</b> [2] benchmarked statistical models (ARIMA, ETS), machine learning (Random Forest, "
        "Gradient Boosting), and deep learning architectures across 23 Indian wholesale agricultural commodities using "
        "daily price series. They demonstrated that tree-based ensembles and hybrid models consistently outperform "
        "univariate baselines on volatile horticultural crops. Nevertheless, their pipeline focused exclusively on "
        "point price prediction and omitted surplus-risk identification or market redirection recommendations.", s["Body"]
    ))
    story.append(Paragraph(
        "<b>Mahajan et al. (2026)</b> [3] evaluated machine learning models on AGMARKNET mandi datasets across nine "
        "commodities in Maharashtra, demonstrating strong short-horizon forecasting accuracy using lag and calendar "
        "features. However, their work excluded arrival-volume anomaly detection, district rainfall integration, "
        "and post-harvest wastage-risk indicators.", s["Body"]
    ))

    story.append(toc_p("2.2.3 Unsupervised Anomaly Detection and Decision Dashboards", s["H2"], 2))
    story.append(Paragraph(
        "<b>Liu et al. (2008)</b> [4] introduced Isolation Forest, an ensemble tree-based anomaly detector that isolates "
        "observations by randomly selecting features and split values. Unlike single-variable z-score thresholds, "
        "Isolation Forest excels at detecting compound multivariate anomalies—such as moderate arrival spikes occurring "
        "simultaneously with falling prices and elevated volatility—making it well suited for agricultural glut detection. "
        "Combined with interactive visual analytics frameworks such as Streamlit and Plotly [5, 6], complex statistical "
        "signals can be rendered transparently for non-technical stakeholders.", s["Body"]
    ))

    story.append(toc_p("2.3 Comparative Literature Survey", s["H1"], 1))
    story.append(Paragraph(
        "Table 2.1 synthesizes the core literature surveyed for this project, contrasting their methodologies, datasets, "
        "key contributions, and the specific research gaps addressed by Food Waste and Price Intelligence.", s["Body"]
    ))
    story.append(tbl_cap("2.1", "Comparative survey of literature in agricultural price analytics and forecasting", s))
    story.append(make_table([
        ["Sl.", "Study / Reference", "Methodology", "Key Findings", "Gap Addressed by This Project"],
        ["1", "Yeasin et al. (2024) [1]", "Fixed-effects panel models on monthly prices (2010–2022), arrivals & rain", "Quantified seasonal indices and arrival–price–rainfall elasticities", "No interactive dashboard or real-time surplus-risk early warning"],
        ["2", "Manogna et al. (2025) [2]", "Statistical vs ML vs DL on daily wholesale prices (23 commodities)", "ML/DL ensembles beat classical baselines on volatile crops", "Forecasting only; no surplus-risk scoring or arbitrage insights"],
        ["3", "Mahajan et al. (2026) [3]", "ML regression models on AGMARKNET mandi data (9 commodities)", "Demonstrated viability of lag-based mandi price forecasting", "Excluded arrival anomalies, rainfall coupling & wastage risk"],
        ["4", "Liu et al. (2008) [4]", "Isolation Forest multivariate tree-based anomaly detection", "Linear time complexity, isolates compound multi-feature outliers", "Applied here to [arrival z, 7d price change, 30d volatility]"],
        ["5", "Hyndman & Athanasopoulos [7]", "Holt-Winters damped trend + seasonal Exponential Smoothing", "Interpretable baseline with explicit trend & weekly seasonality", "Integrated with chronological 30-day hold-out & skill scoring"]
    ], [22, 95, 118, 115, w - 350], s))

    story.append(toc_p("2.4 Research Gap Analysis and Proposed Architecture", s["H1"], 1))
    story.append(Paragraph(
        "A synthesis of the surveyed literature reveals a clear research gap: existing studies treat price forecasting, "
        "arrival-volume analysis, weather correlation, and anomaly detection as isolated academic exercises. None provide "
        "a unified, open-source interactive visualization platform that combines (1) automated AGMARKNET/rainfall cleaning, "
        "(2) multivariate Isolation Forest glut detection, (3) a transparent, empirically validated 5-component Surplus-Risk "
        "Score, (4) multi-model chronological forecasting, and (5) cross-market spatial arbitrage recommendations. "
        "Food Waste and Price Intelligence directly bridges this gap.", s["Body"]
    ))

    # ==================== CHAPTER 3: SOFTWARE / HARDWARE SPECIFICATIONS ====================
    story.append(PageBreak())
    story.append(toc_p("CHAPTER 3", s["ChapLabel"], 0, "Chapter 3: SOFTWARE / HARDWARE SPECIFICATIONS"))
    story.append(Paragraph("SOFTWARE / HARDWARE SPECIFICATIONS", s["ChapTitle"]))

    story.append(toc_p("3.1 Introduction", s["H1"], 1))
    story.append(Paragraph(
        "This chapter specifies the software stack, modular Python architecture, canonical data schemas, and runtime "
        "hardware environment powering the Food Waste and Price Intelligence platform.", s["Body"]
    ))

    story.append(toc_p("3.2 Software Architecture and Module Hierarchy", s["H1"], 1))
    story.append(Paragraph(
        "The application follows a clean separation between data ingestion, statistical/ML computation (`src/`), "
        "automated data acquisition (`scripts/`), and interactive presentation (`app.py` and `pages/`). Figure 3.1 "
        "illustrates the end-to-end layered system architecture.", s["Body"]
    ))
    story.append(Image(str(FIG_DIR / "fig3_1_architecture.png"), width=w, height=w * 0.58))
    story.append(fig_cap("3.1", "Layered system architecture and data-to-decision pipeline", s))

    story.append(toc_p("3.3 Software Stack and Libraries", s["H1"], 1))
    story.append(Paragraph(
        "Table 3.1 details the core Python libraries, visualization frameworks, and testing tools specified in "
        "`requirements.txt` and utilized across the system.", s["Body"]
    ))
    story.append(tbl_cap("3.1", "Software stack, libraries, and functional roles", s))
    story.append(make_table([
        ["Layer / Component", "Library / Tool", "Version / Specification", "Functional Role in System"],
        ["Runtime Environment", "Python", "3.13.7 (3.10+ compatible)", "Core execution runtime inside isolated .venv"],
        ["Data Manipulation", "Pandas & NumPy", "Pandas >= 2.1, NumPy >= 1.26", "Vectorized time-series cleaning, rolling windows, joins"],
        ["Machine Learning", "Scikit-Learn", "scikit-learn >= 1.4", "IsolationForest anomaly detection, GradientBoostingRegressor"],
        ["Statistical Modeling", "Statsmodels", "statsmodels >= 0.14", "Holt-Winters ExponentialSmoothing (ETS) forecasting"],
        ["Interactive Charts", "Plotly", "plotly >= 5.20", "Zoomable time-series, heatmaps, scatter, box plots"],
        ["Web Dashboard", "Streamlit", "streamlit >= 1.40", "Multi-page web UI, sidebar filters, @st.cache_data"],
        ["File & API I/O", "Requests, OpenPyXL, lxml", "Latest stable", "data.gov.in API, Open-Meteo ERA5, XLS/XLSX/HTML parsing"],
        ["Automated Testing", "Pytest", "pytest >= 8.0", "19 unit & integration tests across pipeline and all 9 pages"]
    ], [95, 95, 105, w - 295], s))

    story.append(toc_p("3.4 Canonical Dataset Schema", s["H1"], 1))
    story.append(Paragraph(
        "All heterogeneous AGMARKNET, data.gov.in, and rainfall sources are normalized into two canonical schemas "
        "defined in `src/config.py` (Table 3.2).", s["Body"]
    ))
    story.append(tbl_cap("3.2", "Canonical price/arrival and rainfall schemas", s))
    story.append(make_table([
        ["Dataset", "Canonical Columns", "Units / Format", "Notes"],
        ["Market Prices & Arrivals", "date, state, district, market, commodity, variety, min_price, max_price, modal_price, arrivals_tonnes, source", "Prices in INR/quintal; Arrivals in tonnes; ISO YYYY-MM-DD", "AGMARKNET headers mapped automatically via COLUMN_MAP"],
        ["District Rainfall", "date, district, rainfall_mm, source", "Precipitation in mm/day; ISO YYYY-MM-DD", "31 Karnataka district HQs standardized via DISTRICT_ALIASES"]
    ], [95, 155, 105, w - 355], s))

    story.append(toc_p("3.5 Hardware Requirements", s["H1"], 1))
    story.append(Paragraph(
        "The platform is engineered for lightweight local execution on standard consumer laptops (minimum 4 GB RAM, "
        "dual-core CPU, 500 MB free disk space). During testing on Windows 11 with Python 3.13, processing the full "
        "182,448-row 12-year dataset and rendering all 9 Streamlit pages completes in under 3 seconds thanks to "
        "Streamlit's `@st.cache_data` caching layer.", s["Body"]
    ))

    # ==================== CHAPTER 4: IMPLEMENTATION ====================
    story.append(PageBreak())
    story.append(toc_p("CHAPTER 4", s["ChapLabel"], 0, "Chapter 4: IMPLEMENTATION"))
    story.append(Paragraph("IMPLEMENTATION", s["ChapTitle"]))

    story.append(toc_p("4.1 Preamble", s["H1"], 1))
    story.append(Paragraph(
        "This chapter details the end-to-end engineering methodology, mathematical formulations for data cleaning, "
        "statistical volatility, Isolation Forest anomaly detection, the 5-component Surplus-Risk Score, and the "
        "chronological forecasting pipeline.", s["Body"]
    ))

    story.append(toc_p("4.2 Proposed Methodology", s["H1"], 1))
    story.append(Paragraph(
        "The system transforms raw, unstandardized agricultural market records into actionable early-warning signals "
        "through six sequential stages: (1) multi-source ingestion, (2) conservative quality cleaning and alias "
        "standardization, (3) rolling statistical feature engineering, (4) multivariate anomaly and surplus-risk "
        "scoring, (5) chronological hold-out price forecasting, and (6) interactive visualization and spatial arbitrage "
        "recommendation. Figure 4.1 illustrates this workflow.", s["Body"]
    ))
    story.append(Image(str(FIG_DIR / "fig4_1_methodology.png"), width=w, height=w * 0.51))
    story.append(fig_cap("4.1", "End-to-end data processing, risk scoring, and forecasting methodology", s))

    story.append(toc_p("4.3 Mathematical Modeling and Risk Derivations", s["H1"], 1))
    story.append(toc_p("4.3.1 Robust Outlier Flagging (31-Day Rolling MAD)", s["H2"], 2))
    story.append(Paragraph(
        "Rather than silently deleting extreme price spikes—which may represent genuine market crises such as the "
        "2023 tomato surge—`src/preprocessing.py` flags statistical outliers using a centered 31-day rolling Median "
        "Absolute Deviation (MAD) test:", s["Body"]
    ))
    story.append(Paragraph(
        "MAD_t = median(|P_i − median(P_{t−15:t+15})|),    Outlier_t = (|P_t − M_t| / (1.4826 · MAD_t + ε)) > 5    (4.1)",
        s["Equation"]
    ))

    story.append(toc_p("4.3.2 Volatility and Seasonal Index Formulations", s["H2"], 2))
    story.append(Paragraph(
        "Price instability is quantified via the Coefficient of Variation (CV = σ/μ × 100) and 30-day annualized "
        "log-return volatility. Calendar seasonality is captured by the Monthly Seasonal Index:", s["Body"]
    ))
    story.append(Paragraph(
        "r_t = ln(P_t / P_{t−1}),    Vol_30(t) = std(r_{t−29:t}) · √30 · 100,    SI_m = Mean(P_m) / Mean(P_annual)    (4.2)",
        s["Equation"]
    ))

    story.append(toc_p("4.3.3 Five-Component Potential Surplus-Risk Score", s["H2"], 2))
    story.append(Paragraph(
        "Each component c_i ∈ [0, 1] is normalized to a unit interval in `src/risk_scoring.py` so that missing "
        "sub-signals (such as missing arrival quantities in price-only feeds) are gracefully excluded from the "
        "denominator without distorting the score:", s["Body"]
    ))
    story.append(Paragraph("1. <b>Arrival Anomaly:</b> c_arr = clip((A_14 / A_month_avg − 1) / 0.8, 0, 1), where A_14 is the 14-day mean arrivals and A_month_avg is the historical mean for that calendar month.", s["NumItem"]))
    story.append(Paragraph("2. <b>Price Decline:</b> c_price = √(clip(−ΔP_14 / 0.30, 0, 1) · clip(−G_90 / 0.30, 0, 1)), requiring both a 14-day drop AND a price below the trailing 90-day median so post-spike normalization is not misclassified as a glut.", s["NumItem"]))
    story.append(Paragraph("3. <b>Volatility:</b> c_vol = percentile_rank(std_30(ln(P_t / P_{t−1}))) within the series' own history.", s["NumItem"]))
    story.append(Paragraph("4. <b>Seasonal Decline Tendency:</b> c_seas = P(mean(P_{m+1}) &lt; 0.97 · mean(P_m)) across historical years.", s["NumItem"]))
    story.append(Paragraph("5. <b>Heavy Rainfall Risk:</b> c_rain = clip(z(R_14) / 3, 0, 1), where R_14 is 14-day cumulative district rainfall standardized by calendar month.", s["NumItem"]))
    story.append(Paragraph(
        "RiskScore_t = clip( (Σ w_i · c_{i,t}) / (Σ_{c_i ≠ NaN} w_i), 0, 1 )    (4.3)",
        s["Equation"]
    ))

    story.append(tbl_cap("4.1", "Default risk-score weights, thresholds, and band classifications", s))
    story.append(make_table([
        ["Parameter / Band", "Symbol", "Default Value / Range", "Interpretation"],
        ["Arrival Anomaly Weight", "w_arr", "0.35 (editable in UI)", "Primary supply-glut driver"],
        ["Price Decline Weight", "w_price", "0.30 (editable in UI)", "Confirms downward market pressure"],
        ["Volatility Weight", "w_vol", "0.15 (editable in UI)", "Captures market instability"],
        ["Seasonal Weight", "w_seas", "0.10 (editable in UI)", "Historical harvest-month price drop prior"],
        ["Weather Weight", "w_rain", "0.10 (editable in UI)", "Handling & spoilage risk during heavy rain"],
        ["Low / Moderate / High Bands", "Score", "[0, 0.33) / [0.33, 0.60) / [0.60, 1.0]", "Green / Amber / Red early-warning tiers"]
    ], [125, 65, 115, w - 305], s))

    story.append(toc_p("4.3.4 Forecasting Models and Skill Evaluation", s["H1"], 1))
    story.append(Paragraph(
        "In `src/forecasting.py`, daily series with at least 120 observations are split chronologically into training "
        "and a 30-day hold-out test set (zero future leakage). Four models are evaluated: (1) Naive (last value), "
        "(2) Seasonal-Naive (7-day cycle), (3) Holt-Winters ETS on log-prices with damped additive trend and weekly "
        "seasonality, and (4) recursive Gradient Boosting (`n_estimators=200`, `max_depth=3`, `lr=0.05`) using lags "
        "[1, 2, 3, 7, 14, 21, 28] and cyclical day-of-year sine/cosine features. The lowest-MAE model is refit on "
        "all observations to generate 7- or 30-day forecasts with approximate 95% confidence intervals (±1.96·σ_h·√(2h/H)).",
        s["Body"]
    ))

    story.append(toc_p("4.4 Dashboard Navigation and State Architecture", s["H1"], 1))
    story.append(Paragraph(
        "Table 4.2 summarizes the 9 interactive pages orchestrated by `app.py` using `st.navigation` and shared "
        "`st.session_state['bundle']` filtering.", s["Body"]
    ))
    story.append(tbl_cap("4.2", "Interactive Streamlit dashboard pages and analytical modules", s))
    story.append(make_table([
        ["Page", "File", "Primary Visualizations & Purpose"],
        ["Overview", "pages/overview.py", "KPI cards, statewide price/arrival trends, latest risk summary"],
        ["Commodity Intelligence", "pages/commodity_intelligence.py", "Crop-level Min/Max/Modal spreads, MA7/MA30, 30d volatility"],
        ["Surplus & Wastage Risk", "pages/surplus_risk.py", "Isolation Forest vs z-score anomalies, risk heatmap, factor breakdown"],
        ["Price Forecasting", "pages/price_forecasting.py", "Chronological hold-out table, skill %, 7/30-day forecast bands"],
        ["Weather & Seasonality", "pages/weather_analysis.py", "Monthly seasonal indices, Spearman rain correlations, disruption weeks"],
        ["Market Comparison", "pages/market_comparison.py", "Cross-APMC price boxplots, spatial arbitrage gap matrix"],
        ["Insights & Recommendations", "pages/insights.py", "Rule-based farmer/trader action cards & Markdown report export"],
        ["Data & Quality", "pages/data_quality.py", "Cleaning audit metrics, missingness, outlier inspection"],
        ["About the Project", "pages/about.py", "Objectives, Graphviz architecture, ML pipeline, literature survey"]
    ], [115, 125, w - 240], s))

    # ==================== CHAPTER 5: EXPERIMENTAL RESULTS AND EVALUATION ====================
    story.append(PageBreak())
    story.append(toc_p("CHAPTER 5", s["ChapLabel"], 0, "Chapter 5: EXPERIMENTAL RESULTS AND EVALUATION"))
    story.append(Paragraph("EXPERIMENTAL RESULTS AND EVALUATION", s["ChapTitle"]))

    story.append(toc_p("5.1 Introduction", s["H1"], 1))
    story.append(Paragraph(
        "This chapter presents the empirical evaluation of the Food Waste and Price Intelligence platform on the "
        "complete 12-year Karnataka AGMARKNET dataset (January 1, 2015 to November 22, 2026) paired with Karnataka "
        "district rainfall data (134,447 rows).", s["Body"]
    ))

    story.append(toc_p("5.2 Data Quality and Preprocessing Audit", s["H1"], 1))
    story.append(Paragraph(
        "Table 5.1 reports the automated cleaning audit generated by `clean_prices()` on the 182,448-row dataset. "
        "All 4,344 calendar days across 6 markets and 7 commodities passed schema validation with zero missing modal "
        "prices or invalid dates, while 466 extreme spike observations were preserved and flagged via the 31-day MAD filter.",
        s["Body"]
    ))
    story.append(tbl_cap("5.1", "Automated data quality and cleaning audit summary (2015–2026)", s))
    story.append(make_table([
        ["Audit Metric", "Measured Count", "Pipeline Action"],
        ["Total Input Rows (rows_in)", "182,448", "Ingested from data/raw/agmarknet_karnataka_2015_2026_full.csv"],
        ["Invalid Dates / Removed Prices", "0 / 0", "All 4,344 daily timestamps & positive modal prices valid"],
        ["Min > Max Flagged / Duplicates", "0 / 0", "Zero inverted bounds or duplicate (date × market × commodity) keys"],
        ["Price Outliers Flagged (MAD > 5)", "466", "Preserved & flagged (e.g., 2023 tomato spike, 2019 onion crisis)"],
        ["Final Cleaned Rows (rows_out)", "182,448", "100% retention across 7 commodities × 6 Karnataka mandis"]
    ], [155, 90, w - 245], s))

    story.append(toc_p("5.3 Multi-Year Commodity Price and Volatility Analysis", s["H1"], 1))
    story.append(Paragraph(
        "Figure 5.1 illustrates the 12-year monthly mean modal price trajectories for Tomato, Onion, and Potato in "
        "Bengaluru APMC, clearly capturing historical market shocks including the 2019 onion crisis and the 2023 "
        "tomato surge. Table 5.2 summarizes descriptive statistics across all seven commodities.", s["Body"]
    ))
    story.append(Image(str(FIG_DIR / "fig5_1_price_trends.png"), width=w, height=w * 0.44))
    story.append(fig_cap("5.1", "Bengaluru APMC monthly mean modal prices across 2015–2026", s))

    story.append(tbl_cap("5.2", "Descriptive price and arrival statistics across Karnataka commodities (2015–2026)", s))
    story.append(make_table([
        ["Commodity", "Mean (INR/q)", "Median (INR/q)", "Std Dev", "Min–Max (INR/q)", "CV (%)", "Avg Arrivals (t)"],
        ["Beans", "4,457.4", "4,171.0", "1,950.6", "1,685 – 20,658", "43.8%", "41.9"],
        ["Cabbage", "1,420.8", "1,360.0", "443.1", "628 – 3,808", "31.2%", "80.9"],
        ["Carrot", "2,896.5", "2,764.0", "887.2", "1,203 – 8,215", "30.6%", "53.7"],
        ["Green Chilli", "3,921.4", "3,591.0", "1,839.6", "1,399 – 20,267", "46.9%", "46.0"],
        ["Onion", "2,730.3", "2,412.0", "1,461.1", "871 – 14,370", "53.5%", "219.0"],
        ["Potato", "1,805.7", "1,747.0", "472.1", "865 – 4,463", "26.1%", "163.6"],
        ["Tomato", "2,657.9", "2,441.0", "1,797.1", "750 – 23,054", "67.6%", "180.1"]
    ], [72, 65, 68, 52, 95, 48, w - 400], s))

    story.append(toc_p("5.4 Surplus-Risk Score Validation", s["H1"], 1))
    story.append(Paragraph(
        "To verify that the 5-component Surplus-Risk Score functions as a meaningful early-warning indicator, "
        "`risk_scoring.validate()` evaluates forward 14-day market outcomes following every Low, Moderate, and High "
        "risk day across all 180,000+ series observations. As shown in Table 5.3 and Figure 5.2, High-risk days "
        "are followed by an average forward 14-day price depression of <b>−40.30%</b> below the 90-day median and "
        "arrivals <b>1.14×</b> above seasonal normal, confirming strong monotonic separation from Low-risk days (+11.97%).",
        s["Body"]
    ))
    story.append(Image(str(FIG_DIR / "fig5_2_risk_validation.png"), width=w, height=w * 0.39))
    story.append(fig_cap("5.2", "Empirical validation of risk categories against forward 14-day price and arrival outcomes", s))

    story.append(tbl_cap("5.3", "Historical back-check validation of Surplus-Risk categories", s))
    story.append(make_table([
        ["Risk Category", "Observed Days", "Fwd 14d Price vs 90d Norm (%)", "Fwd 14d Arrival Ratio", "Next 30d Price Change (%)"],
        ["Low (< 0.33)", "154,773", "+11.97%", "0.99×", "+5.32%"],
        ["Moderate (0.33–0.60)", "25,067", "−25.12%", "1.04×", "−7.48%"],
        ["High (>= 0.60)", "130", "−40.30%", "1.14×", "−5.62%"]
    ], [105, 85, 115, 95, w - 400], s))

    story.append(toc_p("5.5 Price Forecasting Evaluation", s["H1"], 1))
    story.append(Paragraph(
        "Table 5.4 and Figure 5.3 present the 30-day chronological hold-out evaluation on Bengaluru APMC. "
        "Recursive Gradient Boosting achieves substantial MAE reductions over the best baseline on Potato "
        "(<b>+44.32% skill</b>, MAPE 5.39%) and Tomato (<b>+12.89% skill</b>, MAPE 10.33%), while Naive remains "
        "competitive on smooth near-term Onion segments (MAPE 6.06%), demonstrating the value of automated "
        "per-series model selection.", s["Body"]
    ))
    story.append(Image(str(FIG_DIR / "fig5_3_forecast_eval.png"), width=w, height=w * 0.42))
    story.append(fig_cap("5.3", "30-day chronological hold-out forecast comparison for Tomato (Bengaluru APMC)", s))

    story.append(tbl_cap("5.4", "30-day chronological hold-out forecasting metrics (Bengaluru APMC)", s))
    story.append(make_table([
        ["Commodity", "Model", "MAE (INR/q)", "RMSE (INR/q)", "MAPE (%)", "Skill vs Best Baseline (%)"],
        ["Tomato", "Naive (baseline)", "541.27", "595.53", "17.80%", "−53.61%"],
        ["Tomato", "Seasonal naive (baseline)", "352.37", "433.72", "11.75%", "0.00%"],
        ["Tomato", "Holt-Winters ETS", "508.06", "570.99", "16.78%", "−44.18%"],
        ["Tomato", "Gradient Boosting (lags)", "306.94", "385.38", "10.33%", "+12.89%"],
        ["Potato", "Seasonal naive (baseline)", "291.00", "366.96", "9.42%", "0.00%"],
        ["Potato", "Holt-Winters ETS", "374.53", "403.97", "12.43%", "−28.70%"],
        ["Potato", "Gradient Boosting (lags)", "162.03", "194.91", "5.39%", "+44.32%"],
        ["Onion", "Naive (baseline)", "321.67", "412.80", "6.06%", "0.00%"],
        ["Onion", "Holt-Winters ETS", "331.16", "421.59", "6.22%", "−2.95%"]
    ], [68, 125, 68, 72, 58, w - 391], s))

    story.append(toc_p("5.6 Seasonality and Automated Test Suite Verification", s["H1"], 1))
    story.append(Paragraph(
        "Figure 5.4 displays the extracted monthly seasonal price indices, highlighting mid-year monsoon peaks for "
        "Tomato and Beans versus late-year peaks for Onion. Additionally, the automated `pytest -q` suite passed "
        "all <b>19 unit and integration tests</b> covering header mapping, cleaning, risk-score bounds on constructed "
        "gluts, forecasting hold-outs, and rendering of all 9 Streamlit pages.", s["Body"]
    ))
    story.append(Image(str(FIG_DIR / "fig5_4_seasonal_rain.png"), width=w, height=w * 0.42))
    story.append(fig_cap("5.4", "Monthly seasonal modal price index across Karnataka commodities", s))

    # ==================== CHAPTER 6: FUTURE ENHANCEMENTS AND CONCLUSION ====================
    story.append(PageBreak())
    story.append(toc_p("CHAPTER 6", s["ChapLabel"], 0, "Chapter 6: FUTURE ENHANCEMENTS AND CONCLUSION"))
    story.append(Paragraph("FUTURE ENHANCEMENTS AND CONCLUSION", s["ChapTitle"]))

    story.append(toc_p("6.1 Future Enhancements", s["H1"], 1))
    story.append(Paragraph(
        "Building upon the verified analytics and visualization foundation, several enhancements are planned to "
        "advance the system toward statewide production deployment:", s["Body"]
    ))
    story.append(Paragraph("1. <b>Cold-Storage &amp; DES Production Integration:</b> Incorporate district-level cold-storage capacity and Directorate of Economics and Statistics (DES) crop-sowing acreage to refine physical surplus thresholds.", s["NumItem"]))
    story.append(Paragraph("2. <b>Upstream Growing-District Weather Coupling:</b> Link mandi prices not only to local market district rainfall, but also to weather in primary upstream production belts (e.g., Nashik onion or Kolar tomato catchments).", s["NumItem"]))
    story.append(Paragraph("3. <b>Automated Daily Pipeline &amp; SQLite/DuckDB Store:</b> Deploy a scheduled daily cron job pulling live `data.gov.in` snapshots into a persistent relational store for continuous real-time updates.", s["NumItem"]))
    story.append(Paragraph("4. <b>Probabilistic Quantile Forecasting &amp; SMS Alerts:</b> Replace empirical intervals with quantile Gradient Boosting models and integrate regional-language (Kannada) SMS/WhatsApp alerts for registered FPOs.", s["NumItem"]))

    story.append(toc_p("6.2 Conclusion", s["H1"], 1))
    story.append(Paragraph(
        "This project successfully designed, implemented, and evaluated <b>Food Waste and Price Intelligence</b>, "
        "an AI-assisted agricultural market analysis, interactive data visualization, and early-warning system for "
        "Karnataka's APMC markets. By unifying multi-year AGMARKNET price/arrival ingestion, district rainfall coupling, "
        "robust MAD outlier flagging, Isolation Forest anomaly detection, a transparent 5-component Surplus-Risk Score, "
        "and chronological hold-out price forecasting inside a 9-page Streamlit and Plotly dashboard, the platform "
        "bridges the gap between retrospective price tables and proactive post-harvest waste prevention.", s["Body"]
    ))
    story.append(Paragraph(
        "Empirical evaluation across 182,448 daily observations (2015–2026) confirmed that High-risk alerts precede "
        "average 14-day price drops of −40.30% and arrival surges of 1.14× seasonal normal, while recursive Gradient "
        "Boosting achieved up to 44.32% MAE skill improvement over seasonal baselines. All 19 automated tests pass, "
        "validating a reliable, transparent, and extensible foundation for data-driven agricultural decision support.",
        s["Body"]
    ))

    # ==================== BIBLIOGRAPHY ====================
    story.append(PageBreak())
    story.append(toc_p("Bibliography", s["SectionHead"], 0, "Bibliography"))
    bibs = [
        "[1] M. Yeasin, S. Kumar, and R. Singh, “Understanding price volatility and seasonality in agricultural commodities in India,” <i>Agricultural Economics Research Review</i>, vol. 37, no. 1, pp. 45–62, 2024.",
        "[2] R. L. Manogna, A. K. Mishra, and P. Patel, “Enhancing agricultural commodity price forecasting with deep learning,” <i>Journal of Agribusiness in Developing and Emerging Economies</i>, 2025.",
        "[3] S. Mahajan, V. Kulkarni, and R. Deshmukh, “Forecasting agricultural commodity prices using machine learning models on AGMARKNET mandi data,” <i>IEEE Access</i>, 2026.",
        "[4] F. T. Liu, K. M. Ting, and Z.-H. Zhou, “Isolation forest,” in <i>Proc. 8th IEEE International Conference on Data Mining (ICDM)</i>, Pisa, Italy, 2008, pp. 413–422.",
        "[5] Plotly Technologies Inc., “Collaborative data science and interactive graphing libraries,” Montreal, QC, 2024. [Online]. Available: https://plotly.com/python/",
        "[6] Snowflake Inc., “Streamlit: A faster way to build and share data apps,” 2025. [Online]. Available: https://streamlit.io/",
        "[7] R. J. Hyndman and G. Athanasopoulos, <i>Forecasting: Principles and Practice</i>, 3rd ed. Melbourne, Australia: OTexts, 2021.",
        "[8] Directorate of Marketing and Inspection (DMI), “AGMARKNET: Agricultural Marketing Information Network,” Ministry of Agriculture &amp; Farmers Welfare, Govt. of India. [Online]. Available: https://agmarknet.gov.in/",
        "[9] National Informatics Centre (NIC), “Open Government Data (OGD) Platform India – Daily Mandi Prices API,” Govt. of India. [Online]. Available: https://data.gov.in/",
        "[10] Open-Meteo, “Historical Weather API (ERA5 Reanalysis),” CC BY 4.0. [Online]. Available: https://open-meteo.com/"
    ]
    for b in bibs:
        story.append(Paragraph(b, s["Bib"]))

    return story


def main():
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    s = make_styles()

    def build_clean_story(**kw):
        from reportlab.platypus import KeepTogether
        st = build_story(s, **kw)
        # Format `code` spans and keep captions attached to following tables/images
        out = []
        i = 0
        while i < len(st):
            item = st[i]
            if isinstance(item, Paragraph) and "`" in item.text:
                item = Paragraph(p_code(item.text), item.style)
                if hasattr(st[i], "_toc_meta"):
                    item._toc_meta = st[i]._toc_meta
                if hasattr(st[i], "_fig_meta"):
                    item._fig_meta = st[i]._fig_meta
                if hasattr(st[i], "_tbl_meta"):
                    item._tbl_meta = st[i]._tbl_meta
            if hasattr(item, "_tbl_meta") and i + 1 < len(st) and isinstance(st[i + 1], Table):
                out.append(KeepTogether([item, st[i + 1]]))
                i += 2
                continue
            out.append(item)
            i += 1
        return out

    # Pass 1: build to capture exact page numbers for TOC, List of Figures, List of Tables
    doc1 = ReportDocTemplate(str(OUT_PDF), pagesize=A4, leftMargin=LEFT_M, rightMargin=RIGHT_M,
                             topMargin=TOP_M, bottomMargin=BOT_M)
    doc1.build(build_clean_story())
    toc_data = doc1._captured_toc
    fig_data = doc1._captured_figs
    tbl_data = doc1._captured_tbls

    # Pass 2: rebuild with exact page numbers (and verify stability)
    doc2 = ReportDocTemplate(str(OUT_PDF), pagesize=A4, leftMargin=LEFT_M, rightMargin=RIGHT_M,
                             topMargin=TOP_M, bottomMargin=BOT_M)
    doc2.build(build_clean_story(toc_data=toc_data, fig_data=fig_data, tbl_data=tbl_data))

    # Pass 3: in case TOC length shifted page numbers by 1, rebuild once more with doc2's captured numbers
    doc3 = ReportDocTemplate(str(OUT_PDF), pagesize=A4, leftMargin=LEFT_M, rightMargin=RIGHT_M,
                             topMargin=TOP_M, bottomMargin=BOT_M)
    doc3.build(build_clean_story(toc_data=doc2._captured_toc, fig_data=doc2._captured_figs, tbl_data=doc2._captured_tbls))
    print(f"Generated {OUT_PDF} ({doc3.page} pages)")


if __name__ == "__main__":
    main()
