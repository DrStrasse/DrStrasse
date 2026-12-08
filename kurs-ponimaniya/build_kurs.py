#!/usr/bin/env python3
"""Build the level-zero Russian comprehension workbook in DOCX, PDF and PPTX."""
from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from pptx import Presentation
from pptx.dml.color import RGBColor as PptRGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches as PptInches, Pt as PptPt
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "Учебник.md"
DOCX_OUT = ROOT / "Учебник_уровень_0.docx"
PDF_OUT = ROOT / "Учебник_уровень_0.pdf"
PPTX_OUT = ROOT / "Первые_шаги_презентация.pptx"

NAVY = "18324B"
TEAL = "2C9A91"
ORANGE = "E99A55"
PALE = "EFF6F5"
PALE_BLUE = "EEF3F9"
INK = "283746"
MUTED = "647586"
WHITE = "FFFFFF"


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_margins(cell, top=140, start=180, bottom=140, end=180) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for edge, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{edge}"))
        if node is None:
            node = OxmlElement(f"w:{edge}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def add_page_field(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend((begin, instr, separate, text, end))


def add_rich_runs(paragraph, text: str, font_name: str = "Arial", size: float | None = None,
                  color: str | None = None) -> None:
    token_re = re.compile(r"(\*\*.+?\*\*|\*.+?\*|`.+?`)")
    pos = 0
    for match in token_re.finditer(text):
        if match.start() > pos:
            run = paragraph.add_run(text[pos:match.start()])
            _style_run(run, font_name, size, color)
        token = match.group(0)
        if token.startswith("**"):
            run = paragraph.add_run(token[2:-2])
            _style_run(run, font_name, size, color)
            run.bold = True
        elif token.startswith("*"):
            run = paragraph.add_run(token[1:-1])
            _style_run(run, font_name, size, color)
            run.italic = True
        else:
            run = paragraph.add_run(token[1:-1])
            _style_run(run, "Consolas", size, color)
        pos = match.end()
    if pos < len(text):
        run = paragraph.add_run(text[pos:])
        _style_run(run, font_name, size, color)


def _style_run(run, font_name: str, size: float | None, color: str | None) -> None:
    run.font.name = font_name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)
    if size:
        run.font.size = Pt(size)
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def add_docx_callout(doc: Document, text: str, quote: bool = False) -> None:
    table = doc.add_table(rows=1, cols=1)
    table.autofit = True
    cell = table.cell(0, 0)
    set_cell_shading(cell, PALE_BLUE if quote else PALE)
    set_cell_margins(cell)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.12
    add_rich_runs(p, text, size=10.5, color=INK)
    if quote:
        for run in p.runs:
            run.italic = True
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def add_cover_docx(doc: Document, lead: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(95)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("УЧЕБНИК-ПРАКТИКУМ · УРОВЕНЬ 0")
    _style_run(r, "Arial", 11, TEAL)
    r.bold = True

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(10)
    r = p.add_run("Учимся понимать")
    _style_run(r, "Arial", 32, NAVY)
    r.bold = True

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(26)
    r = p.add_run("Числа · слова · стихи · логика")
    _style_run(r, "Arial", 17, TEAL)

    add_docx_callout(doc, lead, quote=True)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(30)
    r = p.add_run("12 коротких уроков  ·  10–15 минут  ·  задания и ответы")
    _style_run(r, "Arial", 12, MUTED)
    doc.add_page_break()


def build_docx(lines: list[str], lead: str) -> None:
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(1.8)
    section.bottom_margin = Cm(1.7)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)
    section.header_distance = Cm(0.8)
    section.footer_distance = Cm(0.8)

    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor.from_string(INK)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.12

    for name, size, color in (("Title", 32, NAVY), ("Heading 1", 21, NAVY),
                              ("Heading 2", 15, TEAL), ("Heading 3", 12, NAVY)):
        style = doc.styles[name]
        style.font.name = "Arial"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.space_before = Pt(10 if name != "Title" else 0)
        style.paragraph_format.space_after = Pt(5)

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_rich_runs(header, "УЧИМСЯ ПОНИМАТЬ  ·  УРОВЕНЬ 0", size=8, color=MUTED)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_rich_runs(footer, "Маленький шаг — уже практика  ·  ", size=8, color=MUTED)
    add_page_field(footer)

    add_cover_docx(doc, lead)
    in_body = False
    pending_block = None
    in_answers = False
    for raw in lines:
        line = raw.rstrip()
        if line.strip() == "## С чего начинаем":
            in_body = True
        if not in_body:
            continue
        if not line.strip():
            continue
        if line.strip() == "---":
            continue
        if line.startswith("# "):
            continue
        if line.startswith("*Курс-практикум"):
            continue
        if line.startswith("> Один маленький шаг"):
            continue

        if line.startswith("## Шаги "):
            pending_block = line[3:].strip()
            continue
        if line.startswith("## Ответы и подсказки"):
            doc.add_page_break()
            in_answers = True
            p = doc.add_paragraph(style="Heading 1")
            add_rich_runs(p, line[3:].strip())
            continue
        if line.startswith("## Мои 12 маленьких шагов"):
            doc.add_page_break()
            p = doc.add_paragraph(style="Heading 1")
            add_rich_runs(p, line[3:].strip())
            continue
        if line.startswith("### Урок ") and not in_answers:
            doc.add_page_break()
            if pending_block:
                p = doc.add_paragraph()
                p.paragraph_format.space_after = Pt(2)
                r = p.add_run(pending_block.upper())
                _style_run(r, "Arial", 8.5, TEAL)
                r.bold = True
                pending_block = None
            p = doc.add_paragraph(style="Heading 1")
            add_rich_runs(p, line[4:].strip())
            continue
        if line.startswith("## "):
            p = doc.add_paragraph(style="Heading 1")
            add_rich_runs(p, line[3:].strip())
            continue
        if line.startswith("### "):
            p = doc.add_paragraph(style="Heading 2")
            add_rich_runs(p, line[4:].strip())
            continue
        if line.startswith("> "):
            add_docx_callout(doc, line[2:].strip(), quote=True)
            continue
        if line.startswith("- "):
            p = doc.add_paragraph(style="List Bullet")
            p.paragraph_format.space_after = Pt(3)
            add_rich_runs(p, line[2:].strip())
            continue
        m = re.match(r"^(\d+)\.\s+(.*)$", line)
        if m:
            p = doc.add_paragraph(style="List Number")
            p.paragraph_format.space_after = Pt(3)
            add_rich_runs(p, m.group(2))
            continue
        p = doc.add_paragraph()
        add_rich_runs(p, line)

    doc.core_properties.title = "Учимся понимать — курс-практикум уровня 0"
    doc.core_properties.subject = "12 коротких уроков по математике, чтению и логике"
    doc.core_properties.author = "Учебные материалы"
    doc.core_properties.language = "ru-RU"
    doc.save(DOCX_OUT)


class NumberedCanvas:
    @staticmethod
    def draw(canvas, doc):
        canvas.saveState()
        width, height = A4
        canvas.setStrokeColor(colors.HexColor("#D9E4EA"))
        canvas.setLineWidth(0.5)
        canvas.line(18 * mm, 14 * mm, width - 18 * mm, 14 * mm)
        canvas.setFont("DejaVu", 8)
        canvas.setFillColor(colors.HexColor("#647586"))
        canvas.drawString(19 * mm, 9 * mm, "Учимся понимать · уровень 0")
        canvas.drawRightString(width - 19 * mm, 9 * mm, str(doc.page))
        canvas.restoreState()


def register_pdf_fonts() -> None:
    candidates = [
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/dejavu/DejaVuSans.ttf"),
    ]
    regular = next((p for p in candidates if p.exists()), None)
    if regular is None:
        raise FileNotFoundError("DejaVuSans.ttf is required to embed Cyrillic text in PDF")
    base = regular.parent
    pdfmetrics.registerFont(TTFont("DejaVu", str(regular)))
    bold = base / "DejaVuSans-Bold.ttf"
    italic = base / "DejaVuSans-Oblique.ttf"
    bold_italic = base / "DejaVuSans-BoldOblique.ttf"
    mono = base / "DejaVuSansMono.ttf"
    if not bold.exists():
        bold = regular
    if not italic.exists():
        italic = regular
    if not bold_italic.exists():
        bold_italic = bold
    pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(bold)))
    pdfmetrics.registerFont(TTFont("DejaVu-Italic", str(italic)))
    pdfmetrics.registerFont(TTFont("DejaVu-BoldItalic", str(bold_italic)))
    if mono.exists():
        pdfmetrics.registerFont(TTFont("DejaVu-Mono", str(mono)))
    else:
        pdfmetrics.registerFont(TTFont("DejaVu-Mono", str(regular)))
    pdfmetrics.registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold",
                                  italic="DejaVu-Italic", boldItalic="DejaVu-BoldItalic")


def markdown_to_reportlab(text: str) -> str:
    result = escape(text)
    result = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", result)
    result = re.sub(r"\*(.+?)\*", r"<i>\1</i>", result)
    result = re.sub(r"`(.+?)`", r'<font name="DejaVu-Mono">\1</font>', result)
    return result


def pdf_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="CourseBody", parent=styles["BodyText"], fontName="DejaVu",
                              fontSize=9.6, leading=14, textColor=colors.HexColor("#283746"),
                              spaceAfter=5, allowWidows=0, allowOrphans=0))
    styles.add(ParagraphStyle(name="CourseH1", parent=styles["Heading1"], fontName="DejaVu-Bold",
                              fontSize=20, leading=24, textColor=colors.HexColor("#18324B"),
                              spaceBefore=10, spaceAfter=8, keepWithNext=True))
    styles.add(ParagraphStyle(name="CourseH2", parent=styles["Heading2"], fontName="DejaVu-Bold",
                              fontSize=14, leading=18, textColor=colors.HexColor("#2C817B"),
                              spaceBefore=10, spaceAfter=5, keepWithNext=True))
    styles.add(ParagraphStyle(name="CourseH3", parent=styles["Heading3"], fontName="DejaVu-Bold",
                              fontSize=11, leading=14, textColor=colors.HexColor("#18324B"),
                              spaceBefore=7, spaceAfter=3, keepWithNext=True))
    styles.add(ParagraphStyle(name="CourseList", parent=styles["CourseBody"], leftIndent=14,
                              firstLineIndent=-10, spaceAfter=3))
    styles.add(ParagraphStyle(name="CourseQuote", parent=styles["CourseBody"], leftIndent=10,
                              rightIndent=8, fontName="DejaVu-Italic", textColor=colors.HexColor("#40566A"),
                              leading=15, spaceBefore=3, spaceAfter=5))
    styles.add(ParagraphStyle(name="CoverTitle", fontName="DejaVu-Bold", fontSize=32, leading=38,
                              alignment=TA_CENTER, textColor=colors.HexColor("#18324B"), spaceAfter=10))
    styles.add(ParagraphStyle(name="CoverSub", fontName="DejaVu", fontSize=17, leading=24,
                              alignment=TA_CENTER, textColor=colors.HexColor("#2C817B"), spaceAfter=20))
    styles.add(ParagraphStyle(name="CoverTag", fontName="DejaVu-Bold", fontSize=10, leading=14,
                              alignment=TA_CENTER, textColor=colors.HexColor("#2C9A91"), spaceAfter=16))
    return styles


def make_pdf_callout(text: str, styles, quote=False):
    p = Paragraph(markdown_to_reportlab(text), styles["CourseQuote"])
    table = Table([[p]], colWidths=[170 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EEF3F9" if quote else "#EFF6F5")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#D8E5E7")),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return table


def build_pdf(lines: list[str], lead: str) -> None:
    register_pdf_fonts()
    styles = pdf_styles()
    doc = BaseDocTemplate(str(PDF_OUT), pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm,
                          topMargin=17 * mm, bottomMargin=20 * mm,
                          title="Учимся понимать — курс-практикум уровня 0",
                          author="Учебные материалы",
                          subject="12 коротких уроков по математике, чтению и логике")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="normal")
    doc.addPageTemplates(PageTemplate(id="course", frames=[frame], onPage=NumberedCanvas.draw))
    story = [Spacer(1, 30 * mm), Paragraph("УЧЕБНИК-ПРАКТИКУМ · УРОВЕНЬ 0", styles["CoverTag"]),
             Spacer(1, 8 * mm), Paragraph("Учимся понимать", styles["CoverTitle"]),
             Paragraph("Числа · слова · стихи · логика", styles["CoverSub"]), Spacer(1, 4 * mm),
             make_pdf_callout(lead, styles, quote=True), Spacer(1, 16 * mm),
             Paragraph("12 коротких уроков  ·  10–15 минут  ·  задания и ответы",
                       ParagraphStyle("CoverMeta", fontName="DejaVu", fontSize=11, leading=16,
                                      alignment=TA_CENTER, textColor=colors.HexColor("#647586"))),
             PageBreak()]
    in_body = False
    pending_block = None
    in_answers = False
    for raw in lines:
        line = raw.rstrip()
        if line.strip() == "## С чего начинаем":
            in_body = True
        if not in_body or not line.strip() or line.strip() == "---":
            continue
        if line.startswith("# ") or line.startswith("*Курс-практикум") or line.startswith("> Один маленький шаг"):
            continue
        if line.startswith("## Шаги "):
            pending_block = line[3:].strip()
            continue
        if line.startswith("## Ответы и подсказки"):
            story.append(PageBreak())
            in_answers = True
            story.append(Paragraph(markdown_to_reportlab(line[3:].strip()), styles["CourseH1"]))
            continue
        if line.startswith("## Мои 12 маленьких шагов"):
            story.append(PageBreak())
            story.append(Paragraph(markdown_to_reportlab(line[3:].strip()), styles["CourseH1"]))
            continue
        if line.startswith("### Урок ") and not in_answers:
            story.append(PageBreak())
            if pending_block:
                story.append(Paragraph(markdown_to_reportlab(pending_block.upper()),
                                       ParagraphStyle("BlockLabel", fontName="DejaVu-Bold", fontSize=8,
                                                      leading=10, textColor=colors.HexColor("#2C9A91"),
                                                      spaceAfter=2)))
                pending_block = None
            story.append(Paragraph(markdown_to_reportlab(line[4:].strip()), styles["CourseH1"]))
            continue
        if line.startswith("## "):
            story.append(Paragraph(markdown_to_reportlab(line[3:].strip()), styles["CourseH1"]))
            continue
        if line.startswith("### "):
            story.append(Paragraph(markdown_to_reportlab(line[4:].strip()), styles["CourseH2"]))
            continue
        if line.startswith("> "):
            story.append(make_pdf_callout(line[2:].strip(), styles, quote=True))
            story.append(Spacer(1, 4))
            continue
        if line.startswith("- "):
            story.append(Paragraph("• " + markdown_to_reportlab(line[2:].strip()), styles["CourseList"]))
            continue
        m = re.match(r"^(\d+)\.\s+(.*)$", line)
        if m:
            story.append(Paragraph(m.group(1) + ". " + markdown_to_reportlab(m.group(2)), styles["CourseList"]))
            continue
        story.append(Paragraph(markdown_to_reportlab(line), styles["CourseBody"]))
    doc.build(story)


# Presentation copy is deliberately short: it previews the workbook, it does not replace it.
SLIDES = [
    {"title": "Как заниматься", "cards": [
        ("01 · Один урок", "Открой только один маленький шаг."),
        ("02 · Посмотри", "Прочитай объяснение и пример."),
        ("03 · Попробуй", "Решай без таймера; рисовать можно."),
        ("04 · Объясни", "Скажи своими словами, что понял."),
    ]},
    {"title": "Маршрут: от простого к новому", "cards": [
        ("1–4 · ЧИСЛО", "Считать · складывать · вычитать · сравнивать"),
        ("5–8 · СЛОВА", "Предложения · чтение · стихи · образы"),
        ("9–12 · ЛОГИКА", "Причины · условия · задачи · повторение"),
    ]},
]
LESSON_SLIDES = [
    ("Урок 1 · Сколько?", "Число отвечает на вопрос «сколько?». Цифра записывает число.",
     "● ● ● = три предмета = 3", "Посчитай 4 кружка. Коснись каждого только один раз."),
    ("Урок 2 · Складываем", "Плюс соединяет группы. Считай общий итог.",
     "1 яблоко + 1 яблоко = 2 яблока\n1 + 1 = 2", "Нарисуй две группы по два. Сколько вместе?"),
    ("Урок 3 · Вычитаем", "Минус убирает часть. Мы считаем, сколько осталось.",
     "Было 4 · убрали 1 · осталось 3\n4 − 1 = 3", "Было 5 печений. Два съели. Сколько осталось?"),
    ("Урок 4 · Сравниваем и ищем правило", "Открытая сторона знака смотрит на большее число. В ряду найди повтор.",
     "2 < 3\n● ▲ ● ▲ __ → ●", "Продолжи: 1, 2, 1, 2, 1, __"),
    ("Урок 5 · Слово и предложение", "Предложение соединяет слова в законченное сообщение.",
     "«Кот» — название.\n«Кот спит.» — сообщение.", "Собери: лежит / книга / столе / на"),
    ("Урок 6 · Факт или догадка?", "Факт прямо сказан. Догадку можно предположить, но её надо проверить.",
     "Факт: одна чашка пустая.\nДогадка: кто-то выпил чай.", "Доказывает ли мокрый зонт, что дождь идёт именно сейчас?"),
    ("Урок 7 · Слышим настроение", "Сначала замечай слова. Затем спрашивай, какую картину они создают.",
     "Пушкин, «Зимнее утро»\n«Мороз и солнце; день чудесный!»", "Назови две детали строки. Какое слово выражает оценку?"),
    ("Урок 8 · Видим поэтический образ", "Старое слово можно понять по контексту и проверить в словаре.",
     "«У лукоморья дуб зелёный;\nЗлатая цепь…»\nзлатая = золотая", "Назови предметы из строк. Что ты добавил воображением?"),
    ("Урок 9 · Мнение и причина", "Мнение — моя оценка. Причина объясняет, почему я так думаю.",
     "Мне нравится образ,\nпотому что я вижу солнечное утро.", "Закончи: «Мне нравится…, потому что…»"),
    ("Урок 10 · Если — то", "Связь направленная: обратный вывод нужно проверять отдельно.",
     "Если число = 4, то оно > 2.\nНо > 2 не значит обязательно = 4.", "Если вещь — фрукт, обязана ли она быть яблоком?"),
    ("Урок 11 · Решаем по шагам", "Известно → вопрос → действие → проверка.",
     "3 карандаша + ещё 2\n3 + 2 = 5", "Было 3 сливы, добавили 2, одну съели. Сколько осталось?"),
    ("Урок 12 · Соединяем навыки", "Читай, считай, отделяй факт от догадки и объясняй ответ.",
     "Было 4 карандаша.\nМаша взяла 1.\n4 − 1 = 3", "Зачем Маша положила книгу? Можно ли это узнать из текста?"),
]


def set_slide_bg(slide, hex_color: str) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = PptRGBColor.from_string(hex_color)


def add_text(slide, x, y, w, h, text, *, size=20, color=INK, bold=False,
             align=PP_ALIGN.LEFT, font="Aptos", margin=0.08, valign=MSO_ANCHOR.MIDDLE):
    box = slide.shapes.add_textbox(PptInches(x), PptInches(y), PptInches(w), PptInches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = PptInches(margin)
    tf.margin_top = tf.margin_bottom = PptInches(margin)
    tf.vertical_anchor = valign
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.alignment = align
        p.space_after = PptPt(5)
        for run in p.runs:
            run.font.name = font
            run.font.size = PptPt(size)
            run.font.bold = bold
            run.font.color.rgb = PptRGBColor.from_string(color)
    return box


def add_card(slide, x, y, w, h, label, body, *, accent=TEAL, body_size=20, fill=WHITE):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, PptInches(x), PptInches(y), PptInches(w), PptInches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = PptRGBColor.from_string(fill)
    shape.line.color.rgb = PptRGBColor.from_string("D9E4EA")
    shape.line.width = PptPt(1)
    add_text(slide, x + 0.2, y + 0.12, w - 0.4, 0.34, label.upper(), size=11,
             color=accent, bold=True, valign=MSO_ANCHOR.TOP)
    add_text(slide, x + 0.2, y + 0.47, w - 0.4, h - 0.58, body, size=body_size,
             color=INK, valign=MSO_ANCHOR.TOP)
    return shape


def add_slide_header(slide, title: str, page: int):
    add_text(slide, 0.62, 0.24, 11.9, 0.55, title, size=27, color=NAVY, bold=True, valign=MSO_ANCHOR.MIDDLE)
    add_text(slide, 0.68, 7.12, 6.5, 0.22, "УЧИМСЯ ПОНИМАТЬ  ·  УРОВЕНЬ 0", size=8, color=MUTED, bold=True)
    add_text(slide, 12.1, 7.08, 0.45, 0.25, f"{page:02d}", size=9, color=MUTED, align=PP_ALIGN.RIGHT)
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptInches(0), PptInches(0), PptInches(13.333), PptInches(0.11))
    line.fill.solid(); line.fill.fore_color.rgb = PptRGBColor.from_string(TEAL)
    line.line.fill.background()


def build_pptx() -> None:
    prs = Presentation()
    prs.slide_width = PptInches(13.333)
    prs.slide_height = PptInches(7.5)
    prs.core_properties.title = "Первые шаги — Учимся понимать"
    prs.core_properties.subject = "Слайды к курсу-практикуму уровня 0"
    prs.core_properties.author = "Учебные материалы"

    # Cover
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, NAVY)
    circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, PptInches(9.4), PptInches(0.8), PptInches(2.7), PptInches(2.7))
    circle.fill.solid(); circle.fill.fore_color.rgb = PptRGBColor.from_string(TEAL); circle.line.fill.background()
    circle2 = slide.shapes.add_shape(MSO_SHAPE.OVAL, PptInches(10.6), PptInches(3.25), PptInches(1.25), PptInches(1.25))
    circle2.fill.solid(); circle2.fill.fore_color.rgb = PptRGBColor.from_string(ORANGE); circle2.line.fill.background()
    add_text(slide, 0.86, 0.65, 7.8, 0.45, "УЧЕБНИК-ПРАКТИКУМ · УРОВЕНЬ 0", size=13, color="8ED3C7", bold=True)
    add_text(slide, 0.82, 1.45, 8.5, 1.6, "Учимся\nпонимать", size=42, color=WHITE, bold=True, valign=MSO_ANCHOR.TOP)
    add_text(slide, 0.9, 3.45, 8.2, 0.75, "Числа · слова · стихи · логика", size=22, color="DDE8EF")
    add_text(slide, 0.9, 4.65, 8.0, 0.9, "12 коротких уроков  ·  10–15 минут\nБез гонки. С примерами, заданиями и ответами.", size=17, color=WHITE)
    add_text(slide, 0.9, 6.92, 7.4, 0.25, "Один маленький шаг — уже работа.", size=11, color="BFD0DB", bold=True)

    # How to and route
    slide = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(slide, "F7FAFC")
    add_slide_header(slide, SLIDES[0]["title"], 2)
    cards = SLIDES[0]["cards"]
    for i, (label, body) in enumerate(cards):
        x = 0.7 + (i % 2) * 6.0
        y = 1.35 + (i // 2) * 2.35
        add_card(slide, x, y, 5.65, 1.85, label, body, accent=TEAL if i % 2 == 0 else ORANGE, body_size=19, fill=WHITE)
    add_text(slide, 0.85, 6.35, 11.5, 0.45, "Можно остановиться после одного задания. Повторение тоже считается практикой.", size=15, color=NAVY, bold=True, align=PP_ALIGN.CENTER)

    slide = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(slide, "F7FAFC")
    add_slide_header(slide, SLIDES[1]["title"], 3)
    route = SLIDES[1]["cards"]
    route_colors = [TEAL, ORANGE, NAVY]
    for i, (label, body) in enumerate(route):
        x = 0.72 + i * 4.18
        add_card(slide, x, 2.0, 3.75, 2.55, label, body, accent=route_colors[i], body_size=20, fill=WHITE)
    add_text(slide, 0.9, 5.45, 11.5, 0.8, "Иди в своём темпе: сначала узнаём количество, потом понимаем слова, затем связываем мысли.", size=18, color=INK, align=PP_ALIGN.CENTER)

    for idx, (title, idea, example, task) in enumerate(LESSON_SLIDES, start=4):
        slide = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(slide, "F7FAFC")
        add_slide_header(slide, title, idx)
        add_card(slide, 0.72, 1.18, 11.9, 1.35, "ГЛАВНАЯ МЫСЛЬ", idea, accent=TEAL, body_size=19)
        add_card(slide, 0.72, 2.88, 11.9, 1.65, "ПОСМОТРИ НА ПРИМЕР", example, accent=ORANGE, body_size=22)
        add_card(slide, 0.72, 4.88, 11.9, 1.55, "ПОПРОБУЙ САМ", task, accent=NAVY, body_size=18)

    # Close with the four reusable reading questions.
    slide = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(slide, NAVY)
    add_text(slide, 0.72, 0.45, 11.8, 0.7, "Готово — не значит идеально", size=30, color=WHITE, bold=True)
    add_text(slide, 0.78, 1.36, 11.6, 0.5, "Значит: ты уделил время и сделал один шаг.", size=19, color="BFD0DB")
    questions = [
        "Что здесь прямо сказано?",
        "Что я пока только предполагаю?",
        "Какая деталь помогает проверить ответ?",
        "Могу ли я объяснить это простыми словами?",
    ]
    for i, q in enumerate(questions):
        y = 2.15 + i * 0.86
        add_text(slide, 1.0, y, 0.55, 0.48, f"{i+1:02d}", size=17, color="8ED3C7", bold=True)
        add_text(slide, 1.75, y, 10.6, 0.5, q, size=20, color=WHITE)
    add_text(slide, 0.8, 6.45, 11.8, 0.42, "Выбери один понятный урок — и повтори его, когда захочешь.", size=16, color="F6C28B", bold=True, align=PP_ALIGN.CENTER)

    prs.save(PPTX_OUT)


def main() -> None:
    if not SOURCE.exists():
        raise SystemExit(f"Missing source file: {SOURCE}")
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    lesson_count = sum(1 for line in lines if re.match(r"^### Урок \d+\.", line))
    if lesson_count != 12:
        raise SystemExit(f"Expected 12 lessons, found {lesson_count}")
    lead = "Один маленький шаг — уже работа. Здесь не нужно спешить, угадывать «правильный умный ответ» или доказывать, что ты способен. Мы тренируем навык понимать: замечать, связывать, проверять и объяснять."
    build_docx(lines, lead)
    build_pdf(lines, lead)
    build_pptx()
    print(f"DOCX: {DOCX_OUT} ({DOCX_OUT.stat().st_size:,} bytes)")
    print(f"PDF:  {PDF_OUT} ({PDF_OUT.stat().st_size:,} bytes)")
    print(f"PPTX: {PPTX_OUT} ({PPTX_OUT.stat().st_size:,} bytes; {len(Presentation(str(PPTX_OUT)).slides)} slides)")


if __name__ == "__main__":
    main()
