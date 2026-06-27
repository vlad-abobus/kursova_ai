import json
import logging
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from config import (
    LANG, LANGUAGE,
    UNIVERSITY, FACULTY, DEPARTMENT, DISCIPLINE,
    STUDENT_NAME, STUDENT_GROUP, SUPERVISOR_NAME,
    CITY, YEAR,
)
from utils.text_cleaner import clean_text

logger = logging.getLogger(__name__)

FONT_NAME = "Times New Roman"
BLACK = RGBColor(0, 0, 0)

_BULLET_LINE = re.compile(r"^-\s+(.+)$")
_NUMBERED_LINE = re.compile(r"^(\d+)\.\s+(.+)$")
_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*]')


def make_docx_filename(title: str, fallback: str = "output_coursework") -> str:
    name = (title or "").strip()
    name = _INVALID_FILENAME_CHARS.sub("", name)
    name = name.replace("«", "").replace("»", "")
    name = re.sub(r"\s+", " ", name).strip(" .")
    if not name:
        return f"{fallback}.docx"
    if len(name) > 120:
        name = name[:120].rstrip()
    return f"{name}.docx"


class DocxExporter:
    def __init__(self, path: str = "progress.json"):
        self.path = path
        with open(path, "r", encoding="utf-8") as f:
            self.data = json.load(f)

    def _set_font(self, run, name=FONT_NAME, size=Pt(14), bold=False):
        run.font.name = name
        run.font.size = size
        run.font.color.rgb = BLACK
        run.bold = bold
        rpr = run._element.get_or_add_rPr()
        rFonts = rpr.find(qn("w:rFonts"))
        if rFonts is None:
            rFonts = OxmlElement("w:rFonts")
            rpr.insert(0, rFonts)
        rFonts.set(qn("w:ascii"), name)
        rFonts.set(qn("w:hAnsi"), name)
        rFonts.set(qn("w:cs"), name)
        rFonts.set(qn("w:eastAsia"), name)

    def _reset_paragraph_spacing(self, paragraph, *, line_spacing=1.5):
        pf = paragraph.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = line_spacing

    def _add_page_number_field(self, paragraph):
        run = paragraph.add_run()
        self._set_font(run, size=Pt(14))

        fld_char_begin = OxmlElement("w:fldChar")
        fld_char_begin.set(qn("w:fldCharType"), "begin")

        instr_text = OxmlElement("w:instrText")
        instr_text.set(qn("xml:space"), "preserve")
        instr_text.text = "PAGE"

        fld_char_end = OxmlElement("w:fldChar")
        fld_char_end.set(qn("w:fldCharType"), "end")

        run._r.append(fld_char_begin)
        run._r.append(instr_text)
        run._r.append(fld_char_end)

    def _setup_section(self, section):
        section.top_margin = Cm(2)
        section.bottom_margin = Cm(2)
        section.left_margin = Cm(3)
        section.right_margin = Cm(1)
        section.different_first_page_header_footer = True

        header = section.header
        header.is_linked_to_previous = False
        hp = header.paragraphs[0] if header.paragraphs else header.add_paragraph()
        hp.clear()
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        self._reset_paragraph_spacing(hp, line_spacing=1.0)
        self._add_page_number_field(hp)

        first_header = section.first_page_header
        first_header.is_linked_to_previous = False
        if first_header.paragraphs:
            first_header.paragraphs[0].clear()

    def _add_centered(
        self, parent, text, size=Pt(14), bold=False,
        space_before=Pt(0), space_after=Pt(0), line_spacing=1.0,
    ):
        p = parent.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = space_before
        p.paragraph_format.space_after = space_after
        p.paragraph_format.line_spacing = line_spacing
        run = p.add_run(text)
        self._set_font(run, size=size, bold=bold)
        return p

    def _add_right(
        self, parent, text, size=Pt(14), bold=False,
        space_before=Pt(0), space_after=Pt(0),
    ):
        p = parent.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = space_before
        p.paragraph_format.space_after = space_after
        p.paragraph_format.line_spacing = 1.0
        run = p.add_run(text)
        self._set_font(run, size=size, bold=bold)
        return p

    def _build_title_page(self, doc: Document):
        lang = LANG[LANGUAGE]

        self._add_centered(doc, UNIVERSITY, size=Pt(14), bold=True, space_after=Pt(6))
        self._add_centered(doc, FACULTY, size=Pt(12), space_after=Pt(3))
        self._add_centered(doc, DEPARTMENT, size=Pt(12), space_after=Pt(0))

        self._add_centered(
            doc, lang["title_page_label"],
            size=Pt(18), bold=True,
            space_before=Cm(5), space_after=Pt(18),
        )

        self._add_centered(
            doc, f"{lang['by_discipline']} {lang['discipline']}: «{DISCIPLINE}»",
            size=Pt(14), space_after=Pt(12),
        )
        self._add_centered(
            doc, f"{lang['on_topic']}:",
            size=Pt(14), space_after=Pt(6),
        )
        self._add_centered(
            doc, f"«{self.data.get('title', '')}»",
            size=Pt(16), bold=True, space_after=Pt(0),
        )

        self._add_right(doc, lang["done_by"], space_before=Cm(6), space_after=Pt(3))
        self._add_right(doc, f"{lang['student_group']} {STUDENT_GROUP}", space_after=Pt(3))
        self._add_right(doc, STUDENT_NAME, bold=True, space_after=Pt(18))

        self._add_right(doc, lang["supervisor"], space_after=Pt(3))
        self._add_right(doc, SUPERVISOR_NAME, space_after=Pt(0))

        self._add_centered(
            doc, f"{CITY} – {YEAR}",
            size=Pt(14), space_before=Cm(3),
        )

    def _style_document(self, doc: Document):
        normal = doc.styles["Normal"]
        normal.font.name = FONT_NAME
        normal.font.size = Pt(14)
        normal.font.color.rgb = BLACK
        pf = normal.paragraph_format
        pf.line_spacing = 1.5
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf.first_line_indent = Cm(1.25)
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)

        h1 = doc.styles["Heading 1"]
        h1.font.name = FONT_NAME
        h1.font.size = Pt(16)
        h1.font.bold = True
        h1.font.color.rgb = BLACK
        pf1 = h1.paragraph_format
        pf1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf1.space_before = Pt(12)
        pf1.space_after = Pt(12)
        pf1.first_line_indent = Cm(0)
        pf1.keep_with_next = False
        pf1.page_break_before = False

        h2 = doc.styles["Heading 2"]
        h2.font.name = FONT_NAME
        h2.font.size = Pt(14)
        h2.font.bold = True
        h2.font.color.rgb = BLACK
        pf2 = h2.paragraph_format
        pf2.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf2.space_before = Pt(12)
        pf2.space_after = Pt(6)
        pf2.first_line_indent = Cm(1.25)
        pf2.keep_with_next = True

    def _apply_heading1(self, heading):
        heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf = heading.paragraph_format
        pf.space_before = Pt(12)
        pf.space_after = Pt(12)
        pf.first_line_indent = Cm(0)
        pf.keep_with_next = False
        pf.page_break_before = False
        for run in heading.runs:
            self._set_font(run, size=Pt(16), bold=True)

    def _apply_heading2(self, heading):
        heading.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf = heading.paragraph_format
        pf.space_before = Pt(12)
        pf.space_after = Pt(6)
        pf.first_line_indent = Cm(1.25)
        pf.keep_with_next = True
        for run in heading.runs:
            self._set_font(run, size=Pt(14), bold=True)

    def _apply_body_paragraph(self, paragraph, *, indent=True):
        pf = paragraph.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf.line_spacing = 1.5
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.first_line_indent = Cm(1.25) if indent else Cm(0)
        for run in paragraph.runs:
            self._set_font(run, size=Pt(14))

    def _add_heading1(self, doc: Document, text: str, *, page_break: bool = False):
        if page_break:
            doc.add_page_break()
        heading = doc.add_heading(text, level=1)
        self._apply_heading1(heading)
        return heading

    def _add_heading2(self, doc: Document, text: str):
        heading = doc.add_heading(text, level=2)
        self._apply_heading2(heading)
        return heading

    def _add_body_text(self, doc: Document, text: str):
        for block in self._parse_content_blocks(text):
            if block["type"] == "paragraph":
                paragraph = doc.add_paragraph(block["text"])
                self._apply_body_paragraph(paragraph)
            elif block["type"] == "bullet_list":
                for item in block["items"]:
                    self._add_list_item(doc, item, numbered=False)
            elif block["type"] == "numbered_list":
                for item in block["items"]:
                    self._add_list_item(doc, item, numbered=True)

    def _parse_content_blocks(self, text: str):
        blocks = []
        paragraph_lines = []
        list_type = None
        list_items = []

        def flush_paragraph():
            nonlocal paragraph_lines
            if paragraph_lines:
                blocks.append({
                    "type": "paragraph",
                    "text": " ".join(paragraph_lines),
                })
                paragraph_lines = []

        def flush_list():
            nonlocal list_type, list_items
            if list_items and list_type:
                blocks.append({
                    "type": "numbered_list" if list_type == "number" else "bullet_list",
                    "items": list_items,
                })
            list_type = None
            list_items = []

        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                flush_paragraph()
                flush_list()
                continue

            bullet = _BULLET_LINE.match(stripped)
            numbered = _NUMBERED_LINE.match(stripped)

            if bullet:
                flush_paragraph()
                if list_type not in (None, "bullet"):
                    flush_list()
                list_type = "bullet"
                list_items.append(bullet.group(1).strip())
                continue

            if numbered:
                flush_paragraph()
                if list_type not in (None, "number"):
                    flush_list()
                list_type = "number"
                list_items.append(numbered.group(2).strip())
                continue

            flush_list()
            paragraph_lines.append(stripped)

        flush_paragraph()
        flush_list()
        return blocks

    def _add_list_item(self, doc: Document, text: str, *, numbered: bool):
        style = "List Number" if numbered else "List Bullet"
        paragraph = doc.add_paragraph(style=style)
        paragraph.clear()
        run = paragraph.add_run(text)
        self._set_font(run, size=Pt(14))
        pf = paragraph.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf.line_spacing = 1.5
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.first_line_indent = Cm(0)
        pf.left_indent = Cm(1.25)
        return paragraph

    def default_output_path(self) -> str:
        return make_docx_filename(self.data.get("title", ""))

    def export(self, output: str | None = None) -> str:
        if output is None:
            output = self.default_output_path()
        doc = Document()
        self._style_document(doc)
        self._setup_section(doc.sections[0])

        self._build_title_page(doc)
        doc.add_page_break()

        lang = LANG[LANGUAGE]

        intro = self.data.get("introduction", lang["intro_title"])
        self._add_heading1(doc, intro)

        intro_text = clean_text(self.data.get("introduction_text", ""))
        if intro_text:
            self._add_body_text(doc, intro_text)

        for chapter in self.data.get("chapters", []):
            ch_title = chapter.get("title", "")
            self._add_heading1(doc, ch_title, page_break=True)

            for sub in chapter.get("subsections", []):
                sub_title = sub.get("title", "")
                self._add_heading2(doc, sub_title)

                text = clean_text(sub.get("text", ""))
                if text:
                    self._add_body_text(doc, text)

        conclusion = self.data.get("conclusion", lang["conclusion_title"])
        self._add_heading1(doc, conclusion, page_break=True)

        conclusion_text = clean_text(self.data.get("conclusion_text", ""))
        if conclusion_text:
            self._add_body_text(doc, conclusion_text)

        refs = self.data.get("references", lang["references_title"])
        self._add_heading1(doc, refs, page_break=True)

        references_text = clean_text(self.data.get("references_text", ""))
        if references_text:
            for line in references_text.splitlines():
                line = line.strip()
                if line:
                    paragraph = doc.add_paragraph(line)
                    self._apply_body_paragraph(paragraph, indent=False)

        doc.save(output)
        logger.info(f"Документ сохранён: {output}")
        return output


if __name__ == "__main__":
    import sys

    path = sys.argv[1] if len(sys.argv) > 1 else "progress.json"
    exporter = DocxExporter(path)
    saved = exporter.export()
    print(f"Сохранено: {saved}")
