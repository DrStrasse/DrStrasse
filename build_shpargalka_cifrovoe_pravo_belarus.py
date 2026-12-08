#!/usr/bin/env python3
"""Build a navigable Belarus-law Word edition of shpargalka_cifrovoe_pravo_belarus.md.

Dependency: python-docx (python -m pip install python-docx)
"""
from __future__ import annotations

import argparse
import html
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.opc.constants import RELATIONSHIP_TYPE as RT

ROOT = Path(__file__).resolve().parent
DEFAULT_SOURCE = ROOT / "shpargalka_cifrovoe_pravo_belarus.md"
DEFAULT_OUTPUT = ROOT / "shpargalka_cifrovoe_pravo_belarus.docx"

NAVY = "17324D"
TEAL = "087E83"
INK = "243746"
MUTED = "5C6B75"
PALE = "EEF5F7"
PALE_ALT = "F5F8FA"
WHITE = "FFFFFF"

INLINE_TOKEN = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\*[^*]+\*|\[[^\]]+\]\([^)]+\))")
ANCHOR_ONLY = re.compile(r'^<a\s+id=["\']([^"\']+)["\']\s*>\s*</a>$', re.I)
LIST_LINE = re.compile(r"^(\s*)([-*+]\s+|\d+\.\s+)(.*)$")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)
    shd.set(qn("w:val"), "clear")


def set_cell_margins(cell, top=75, start=95, bottom=75, end=95) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for side, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{side}"))
        if node is None:
            node = OxmlElement(f"w:{side}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def set_paragraph_border(paragraph, *, side="bottom", color=TEAL, size="10", space="4") -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = p_pr.find(qn("w:pBdr"))
    if p_bdr is None:
        p_bdr = OxmlElement("w:pBdr")
        p_pr.append(p_bdr)
    border = OxmlElement(f"w:{side}")
    border.set(qn("w:val"), "single")
    border.set(qn("w:sz"), size)
    border.set(qn("w:space"), space)
    border.set(qn("w:color"), color)
    p_bdr.append(border)


def add_bookmark(paragraph, name: str, bookmark_id: int) -> None:
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), str(bookmark_id))
    start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), str(bookmark_id))
    # Word requires paragraph properties (w:pPr), when present, to remain first.
    insert_at = 1 if paragraph._p.pPr is not None else 0
    paragraph._p.insert(insert_at, start)
    paragraph._p.append(end)


def add_external_hyperlink(paragraph, label: str, url: str, *, bold=False, italic=False) -> None:
    rid = paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), rid)
    run = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")
    r_style = OxmlElement("w:rStyle")
    r_style.set(qn("w:val"), "Hyperlink")
    r_pr.append(r_style)
    color = OxmlElement("w:color")
    color.set(qn("w:val"), TEAL)
    r_pr.append(color)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    r_pr.append(underline)
    if bold:
        r_pr.append(OxmlElement("w:b"))
    if italic:
        r_pr.append(OxmlElement("w:i"))
    run.append(r_pr)
    text_node = OxmlElement("w:t")
    text_node.text = label
    run.append(text_node)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def add_internal_hyperlink(paragraph, label: str, target: str) -> None:
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("w:anchor"), target)
    hyperlink.set(qn("w:history"), "1")
    run = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")
    r_style = OxmlElement("w:rStyle")
    r_style.set(qn("w:val"), "Hyperlink")
    r_pr.append(r_style)
    color = OxmlElement("w:color")
    color.set(qn("w:val"), TEAL)
    r_pr.append(color)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    r_pr.append(underline)
    run.append(r_pr)
    text_node = OxmlElement("w:t")
    text_node.text = label
    run.append(text_node)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def add_inline(paragraph, text: str, *, bold=False, italic=False, color=None) -> None:
    """Render the small Markdown inline subset used by this study guide."""
    cursor = 0
    for match in INLINE_TOKEN.finditer(text):
        if match.start() > cursor:
            _add_run(paragraph, text[cursor:match.start()], bold=bold, italic=italic, color=color)
        token = match.group(0)
        if token.startswith("**") and token.endswith("**"):
            add_inline(paragraph, token[2:-2], bold=True, italic=italic, color=color)
        elif token.startswith("`") and token.endswith("`"):
            run = paragraph.add_run(token[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt(8.5)
            run.font.color.rgb = RGBColor.from_string(TEAL)
        elif token.startswith("*") and token.endswith("*"):
            add_inline(paragraph, token[1:-1], bold=bold, italic=True, color=color)
        else:
            link_match = re.fullmatch(r"\[([^\]]+)\]\(([^)]+)\)", token)
            if link_match:
                label, destination = link_match.groups()
                if destination.startswith("#"):
                    add_internal_hyperlink(paragraph, label, destination[1:])
                else:
                    add_external_hyperlink(paragraph, label, destination, bold=bold, italic=italic)
            else:
                _add_run(paragraph, token, bold=bold, italic=italic, color=color)
        cursor = match.end()
    if cursor < len(text):
        _add_run(paragraph, text[cursor:], bold=bold, italic=italic, color=color)


def _add_run(paragraph, text: str, *, bold=False, italic=False, color=None):
    run = paragraph.add_run(html.unescape(text))
    run.bold = bold
    run.italic = italic
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    return run


def configure_document(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(1.75)
    section.bottom_margin = Cm(1.65)
    section.left_margin = Cm(1.8)
    section.right_margin = Cm(1.8)
    section.header_distance = Cm(0.8)
    section.footer_distance = Cm(0.8)
    section.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
    normal_rpr = normal._element.get_or_add_rPr()
    language = normal_rpr.find(qn("w:lang"))
    if language is None:
        language = OxmlElement("w:lang")
        normal_rpr.append(language)
    language.set(qn("w:val"), "ru-BY")
    language.set(qn("w:eastAsia"), "ru-BY")
    normal.font.size = Pt(9.5)
    normal.font.color.rgb = RGBColor.from_string(INK)
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.08

    title = doc.styles["Title"]
    title.font.name = "Arial"
    title._element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
    title.font.size = Pt(27)
    title.font.bold = True
    title.font.color.rgb = RGBColor.from_string(NAVY)
    title.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(10)
    title.paragraph_format.space_after = Pt(12)
    title.paragraph_format.keep_with_next = True

    for style_name, size, color in (("Heading 1", 19, NAVY), ("Heading 2", 13.5, TEAL), ("Heading 3", 10.5, NAVY)):
        style = doc.styles[style_name]
        style.font.name = "Arial"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(12 if style_name != "Heading 1" else 16)
        style.paragraph_format.space_after = Pt(5)
        style.paragraph_format.keep_with_next = True

    for list_style in ("List Bullet", "List Number"):
        style = doc.styles[list_style]
        style.font.name = "Arial"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
        style.font.size = Pt(9.3)
        style.paragraph_format.space_after = Pt(2)
        style.paragraph_format.left_indent = Cm(0.65)
        style.paragraph_format.first_line_indent = Cm(-0.3)

    # Running header; the cover page intentionally remains clean.
    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = header.add_run("ЦИФРОВОЕ ПРАВО  ·  РЕСПУБЛИКА БЕЛАРУСЬ")
    run.font.name = "Arial"
    run.font.size = Pt(7.5)
    run.font.bold = True
    run.font.color.rgb = RGBColor.from_string(MUTED)
    set_paragraph_border(header, side="bottom", color="D6E1E8", size="5", space="3")

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = footer.add_run("УЧЕБНЫЙ МАТЕРИАЛ  ·  ")
    r.font.name = "Arial"
    r.font.size = Pt(7.5)
    r.font.color.rgb = RGBColor.from_string(MUTED)
    r = footer.add_run("Стр. ")
    r.font.size = Pt(7.5)
    r.font.color.rgb = RGBColor.from_string(MUTED)
    add_field(r, "PAGE")


def add_field(run, field: str) -> None:
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {field} "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(separate)
    run._r.append(text)
    run._r.append(end)


def is_block_start(line: str) -> bool:
    return bool(
        HEADING.match(line)
        or line.startswith("|")
        or line.startswith(">")
        or LIST_LINE.match(line)
        or ANCHOR_ONLY.match(line)
        or re.fullmatch(r"-{3,}\s*", line)
    )


def split_table_row(line: str) -> list[str]:
    value = line.strip().strip("|")
    return [part.strip() for part in value.split("|")]


def is_table_separator(line: str) -> bool:
    cells = split_table_row(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells)


def add_table(doc: Document, rows: list[list[str]], available_width: float) -> None:
    if not rows:
        return
    columns = max(len(row) for row in rows)
    rows = [row + [""] * (columns - len(row)) for row in rows]
    table = doc.add_table(rows=1, cols=columns)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    tbl_pr = table._tbl.tblPr
    layout = tbl_pr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        tbl_pr.append(layout)
    layout.set(qn("w:type"), "fixed")

    # Give descriptive columns more room without letting a single long cell dominate.
    weights = []
    for col in range(columns):
        longest = max((len(html.unescape(strip_inline(row[col]))) for row in rows), default=10)
        weights.append(max(8, min(38, longest)))
    if columns >= 5:
        weights = [max(12, min(24, weight)) for weight in weights]
    total = sum(weights) or columns
    widths = [available_width * weight / total for weight in weights]
    min_width = min(2.0, available_width / columns)
    widths = [max(min_width, width) for width in widths]
    scale = available_width / sum(widths)
    widths = [width * scale for width in widths]

    for col_idx, cell in enumerate(table.rows[0].cells):
        cell.width = Cm(widths[col_idx])
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_shading(cell, NAVY)
        set_cell_margins(cell)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        add_inline(p, rows[0][col_idx], bold=True, color=WHITE)
        for run in p.runs:
            run.font.size = Pt(8.1)
            run.font.color.rgb = RGBColor.from_string(WHITE)
    set_repeat_table_header(table.rows[0])

    for row_idx, row in enumerate(rows[1:], start=1):
        cells = table.add_row().cells
        for col_idx, cell in enumerate(cells):
            cell.width = Cm(widths[col_idx])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
            set_cell_margins(cell)
            if row_idx % 2 == 0:
                set_cell_shading(cell, PALE_ALT)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            add_inline(p, row[col_idx])
            for run in p.runs:
                if run.font.size is None:
                    run.font.size = Pt(7.8)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(1)
    spacer.paragraph_format.line_spacing = 0.5


def strip_inline(value: str) -> str:
    value = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", value)
    value = re.sub(r"[*`]+", "", value)
    return value


def render_markdown(source: Path, output: Path) -> tuple[int, int, set[str]]:
    text = source.read_text(encoding="utf-8")
    lines = text.splitlines()
    doc = Document()
    configure_document(doc)
    doc.core_properties.title = "Цифровое право — экзаменационный гид (Республика Беларусь)"
    doc.core_properties.subject = "Право Республики Беларусь; проверено на 18 ноября 2026 года; целевая дата актуальности 8 декабря 2026 года"
    doc.core_properties.author = "Учебный материал — Республика Беларусь"
    doc.core_properties.last_modified_by = "Учебный материал — Республика Беларусь"
    doc.core_properties.category = "Учебный материал"
    doc.core_properties.keywords = "цифровое право, Республика Беларусь, экзамен, персональные данные, кибербезопасность"
    doc.core_properties.language = "ru-BY"

    section = doc.sections[0]
    available_width = (section.page_width - section.left_margin - section.right_margin) / 360000
    pending_bookmarks: list[str] = []
    defined_bookmarks: set[str] = set()
    bookmark_id = 0
    table_count = 0
    paragraph_count = 0
    first_title = True

    def finish_paragraph(p, *, center=False, keep_next=False):
        nonlocal bookmark_id, paragraph_count
        if center:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = keep_next
        for name in pending_bookmarks:
            if name in defined_bookmarks:
                raise ValueError(f"Duplicate bookmark: {name}")
            bookmark_id += 1
            add_bookmark(p, name, bookmark_id)
            defined_bookmarks.add(name)
        pending_bookmarks.clear()
        paragraph_count += 1
        return p

    i = 0
    while i < len(lines):
        raw = lines[i]
        line = raw.strip()
        if not line:
            i += 1
            continue

        anchor = ANCHOR_ONLY.fullmatch(line)
        if anchor:
            pending_bookmarks.append(anchor.group(1))
            i += 1
            continue

        heading_match = HEADING.match(line)
        if heading_match:
            level = len(heading_match.group(1))
            heading_text = heading_match.group(2).strip()
            if level == 1:
                if first_title:
                    eyebrow = doc.add_paragraph()
                    eyebrow.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    eyebrow.paragraph_format.space_before = Pt(42)
                    eyebrow.paragraph_format.space_after = Pt(3)
                    r = eyebrow.add_run("ЭКЗАМЕНАЦИОННЫЙ ГИД  ·  22 ВОПРОСА  ·  БЕЛАРУСЬ")
                    r.font.name = "Arial"
                    r.font.size = Pt(9)
                    r.font.bold = True
                    r.font.color.rgb = RGBColor.from_string(TEAL)
                    paragraph_count += 1
                    p = doc.add_paragraph(style="Title")
                    add_inline(p, heading_text, bold=True)
                    p.paragraph_format.space_after = Pt(13)
                    finish_paragraph(p, center=True, keep_next=True)
                    first_title = False
                else:
                    p = doc.add_paragraph(style="Heading 1")
                    add_inline(p, heading_text, bold=True)
                    finish_paragraph(p, keep_next=True)
            else:
                style = {2: "Heading 1", 3: "Heading 2"}.get(level, "Heading 3")
                p = doc.add_paragraph(style=style)
                add_inline(p, heading_text, bold=True)
                plain = strip_inline(heading_text)
                if level == 2 and (plain.startswith(("I. ", "II. ", "III. ", "IV. ", "V. ")) or plain.startswith("Как пользоваться")):
                    p.paragraph_format.page_break_before = True
                if level == 2 and plain.startswith("Ключевые источники"):
                    p.paragraph_format.page_break_before = True
                finish_paragraph(p, keep_next=True)
            i += 1
            continue

        if re.fullmatch(r"-{3,}\s*", line):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(8)
            set_paragraph_border(p, side="bottom", color="CBD9E1", size="5", space="1")
            finish_paragraph(p)
            i += 1
            continue

        if line.startswith("|"):
            raw_rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                current = lines[i].strip()
                if not is_table_separator(current):
                    raw_rows.append(split_table_row(current))
                i += 1
            add_table(doc, raw_rows, available_width)
            table_count += 1
            continue

        if line.startswith(">"):
            quote_lines = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip()[1:].strip())
                i += 1
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.3)
            p.paragraph_format.right_indent = Cm(0.15)
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(7)
            p.paragraph_format.keep_together = True
            p_pr = p._p.get_or_add_pPr()
            shd = OxmlElement("w:shd")
            shd.set(qn("w:fill"), PALE)
            p_pr.append(shd)
            p_bdr = OxmlElement("w:pBdr")
            left = OxmlElement("w:left")
            left.set(qn("w:val"), "single")
            left.set(qn("w:sz"), "22")
            left.set(qn("w:space"), "6")
            left.set(qn("w:color"), TEAL)
            p_bdr.append(left)
            p_pr.append(p_bdr)
            add_inline(p, " ".join(q for q in quote_lines if q))
            finish_paragraph(p)
            continue

        list_match = LIST_LINE.match(line)
        if list_match:
            while i < len(lines):
                candidate = lines[i].strip()
                item_match = LIST_LINE.match(candidate)
                if not item_match:
                    break
                marker = item_match.group(2)
                content = item_match.group(3)
                if re.match(r"\d+\.", marker):
                    # Preserve Markdown numbering instead of relying on Word's list counter.
                    p = doc.add_paragraph()
                    p.paragraph_format.left_indent = Cm(0.72)
                    p.paragraph_format.first_line_indent = Cm(-0.58)
                    p.paragraph_format.space_after = Pt(2)
                    p.add_run(marker)
                    add_inline(p, content)
                else:
                    p = doc.add_paragraph(style="List Bullet")
                    add_inline(p, content)
                p.paragraph_format.keep_together = True
                finish_paragraph(p)
                i += 1
            continue

        # Ordinary paragraph; join source-wrapped lines until the next Markdown block.
        paragraph_lines = [line]
        i += 1
        while i < len(lines):
            next_line = lines[i].strip()
            if not next_line or is_block_start(next_line):
                break
            paragraph_lines.append(next_line)
            i += 1
        paragraph_text = " ".join(paragraph_lines)
        p = doc.add_paragraph()
        p.paragraph_format.widow_control = True
        if paragraph_text.startswith("**Формула:**"):
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(8)
        if paragraph_text.startswith("[↑ К содержанию]"):
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(8)
        add_inline(p, paragraph_text)
        finish_paragraph(p)

    expected = {f"q{i:02d}" for i in range(1, 23)} | {"toc"}
    missing_bookmarks = expected - defined_bookmarks
    internal_targets = set(re.findall(r"\]\(#([^)]+)\)", text))
    missing_targets = internal_targets - defined_bookmarks
    if missing_bookmarks:
        raise ValueError(f"Required navigation bookmarks missing: {sorted(missing_bookmarks)}")
    if missing_targets:
        raise ValueError(f"Internal links have no matching bookmark: {sorted(missing_targets)}")

    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output)
    return paragraph_count, table_count, defined_bookmarks


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    paragraphs, tables, bookmarks = render_markdown(args.source, args.output)
    print(f"Saved: {args.output}")
    print(f"Paragraphs: {paragraphs}; tables: {tables}; navigation bookmarks: {len(bookmarks)}")


if __name__ == "__main__":
    main()
