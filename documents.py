"""Import resumes and export the reviewed draft as editable Word and text-based PDF."""

from dataclasses import dataclass, replace
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.shared import Inches, Pt, RGBColor
from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph as PdfParagraph, SimpleDocTemplate

MAX_TEXT = 24_000
MAX_DRAFT = 30_000
DARK_TEXT = "172536"
WHITE = "FFFFFF"
FONT_DIR = Path(__file__).resolve().parent / "fonts"
pdfmetrics.registerFont(TTFont("ResumeSans", str(FONT_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("ResumeSansBold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))


@dataclass(frozen=True)
class ResumeTemplate:
    accent: str = DARK_TEXT
    centered_title: bool = False
    compact: bool = False
    banded_title: bool = False
    section_rule: str = ""


DEFAULT_TEMPLATE = "classic"
TEMPLATES = {
    DEFAULT_TEMPLATE: ResumeTemplate(),
    "modern": ResumeTemplate(accent="215D82", centered_title=True),
    "compact": ResumeTemplate(compact=True),
    "executive": ResumeTemplate(accent="233D58", banded_title=True, section_rule="top"),
    "studio": ResumeTemplate(accent="39604B", section_rule="left"),
}

ACCENTS = {
    "navy": "233D58",
    "teal": "13655B",
    "copper": "904117",
    "plum": "693959",
}


def select_template(template_id, accent_id):
    if not isinstance(template_id, str) or template_id not in TEMPLATES:
        raise ValueError("Choose a resume template from the gallery.")
    template = TEMPLATES[template_id]
    if accent_id == "default":
        return template
    if not isinstance(accent_id, str) or accent_id not in ACCENTS:
        raise ValueError("Choose an accent color from the gallery.")
    return replace(template, accent=ACCENTS[accent_id])


def set_word_borders(properties, sides, color, *, size, space):
    existing = properties.find(qn("w:pBdr"))
    if existing is not None:
        properties.remove(existing)
    borders = OxmlElement("w:pBdr")
    for side in sides:
        border = OxmlElement(f"w:{side}")
        for key, value in {"val": "single", "sz": size, "space": space, "color": color}.items():
            border.set(qn(f"w:{key}"), str(value))
        borders.append(border)
    properties.insert_element_before(borders, "w:shd", "w:tabs", "w:spacing", "w:ind", "w:jc")


def decorate_word_styles(document, template):
    title = document.styles["Title"]
    if template.centered_title:
        title.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if template.banded_title:
        title.font.color.rgb = RGBColor.from_string(WHITE)
        title.font.bold = True
        title.paragraph_format.left_indent = Pt(11)
        title.paragraph_format.right_indent = Pt(11)
        title.paragraph_format.space_after = Pt(12)
        properties = title.element.get_or_add_pPr()
        shading = OxmlElement("w:shd")
        shading.set(qn("w:val"), "clear")
        shading.set(qn("w:fill"), template.accent)
        properties.insert_element_before(shading, "w:tabs", "w:spacing", "w:ind", "w:jc")
        # Extend the fill around the editable title.
        set_word_borders(properties, ("top", "left", "bottom", "right"), template.accent, size=48, space=0)
    if template.section_rule:
        heading = document.styles["Heading 1"]
        heading.paragraph_format.space_before = Pt(12)
        if template.section_rule == "left":
            heading.paragraph_format.left_indent = Pt(9)
        set_word_borders(
            heading.element.get_or_add_pPr(), (template.section_rule,), template.accent,
            size=20 if template.section_rule == "left" else 6,
            space=5 if template.section_rule == "left" else 3,
        )


class RuledPdfHeading(PdfParagraph):
    """Draw a section rule on the heading so it follows the text across pages."""

    def draw(self):
        canvas = self.canv
        canvas.saveState()
        canvas.setStrokeColor(self.style.textColor)
        if self.style.leftIndent:
            canvas.setLineWidth(2.5)
            canvas.line(1.25, 1, 1.25, self.height - 1)
        else:
            canvas.setLineWidth(0.75)
            canvas.line(0, self.height + 2, self.width, self.height + 2)
        canvas.restoreState()
        super().draw()


def clean_text(text):
    return "".join(
        char for char in text
        if char in "\n\t" or 32 <= ord(char) <= 0xD7FF
        or 0xE000 <= ord(char) <= 0xFFFD or 0x10000 <= ord(char) <= 0x10FFFF
    ).strip()


def extract_resume(extension, data):
    try:
        if extension == "txt":
            lines = [data.decode("utf-8-sig")]
        elif extension == "docx":
            with ZipFile(BytesIO(data)) as archive:
                if sum(item.file_size for item in archive.infolist()) > 32 * 1024 * 1024:
                    raise ValueError("This Word document expands beyond the supported size.")
            lines = []
            for block in Document(BytesIO(data)).iter_inner_content():
                if isinstance(block, Paragraph):
                    lines.append(block.text)
                elif isinstance(block, Table):
                    lines.extend(" | ".join(cell.text for cell in row.cells) for row in block.rows)
        elif extension == "pdf":
            reader = PdfReader(BytesIO(data))
            if reader.is_encrypted:
                raise ValueError("Remove the PDF password before importing.")
            if len(reader.pages) > 15:
                raise ValueError("PDF resumes can have up to 15 pages.")
            lines = [page.extract_text() or "" for page in reader.pages]
        else:
            raise ValueError("Choose a .docx, .pdf, or UTF-8 .txt file.")
    except UnicodeDecodeError as error:
        raise ValueError("Save the text file using UTF-8, or paste the resume text.") from error
    except ValueError:
        raise
    except Exception as error:
        raise ValueError("This file could not be read. Try pasting the resume text.") from error

    result = clean_text("\n".join(lines).replace("\r\n", "\n").replace("\r", "\n"))
    if not result:
        raise ValueError("No text was found. For a scanned PDF, paste the resume text.")
    if len(result) > MAX_TEXT:
        raise ValueError("The resume exceeds 24,000 characters. Paste a shorter version.")
    return result


def resume_lines(text):
    for index, line in enumerate(text.splitlines()):
        line = line.strip()
        if not line:
            continue
        if index == 0:
            yield "title", line
        elif line.startswith("## "):
            yield "heading", line[3:].strip()
        elif line.startswith(("- ", "• ")):
            yield "bullet", line[2:].strip()
        elif line.startswith("### "):
            yield "role", line[4:].strip()
        else:
            yield "body", line


def export_docx(text, template=TEMPLATES[DEFAULT_TEMPLATE]):
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Inches(8.27), Inches(11.69)
    section.top_margin = section.bottom_margin = Inches(0.5 if template.compact else 0.65)
    section.left_margin = section.right_margin = Inches(0.58 if template.compact else 0.75)
    for name, size, spacing in [
        ("Normal", 10, 4), ("Title", 23, 6), ("Heading 1", 11, 4),
        ("Heading 2", 10, 3), ("List Bullet", 10, 3),
    ]:
        style = document.styles[name]
        style.font.name = "Calibri"
        if template.compact:
            size -= 2 if name == "Title" else 0.5
            spacing -= 2
            style.paragraph_format.space_before = Pt(6 if name == "Heading 1" else 0)
            style.paragraph_format.line_spacing = 1.05
        style.font.size = Pt(size)
        color = template.accent if name in {"Title", "Heading 1"} else DARK_TEXT
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_after = Pt(spacing)
        style.paragraph_format.keep_with_next = name in {"Title", "Heading 1", "Heading 2"}

    decorate_word_styles(document, template)

    styles = {"title": "Title", "heading": "Heading 1", "role": "Heading 2",
              "bullet": "List Bullet", "body": "Normal"}
    for kind, content in resume_lines(text):
        document.add_paragraph(content, style=styles[kind])
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def export_pdf(text, template=TEMPLATES[DEFAULT_TEMPLATE]):
    def style(name, size, leading, after, *, before=0, bold=False, keep=False):
        color = template.accent if name in {"title", "heading"} else DARK_TEXT
        align = TA_CENTER if name == "title" and template.centered_title else TA_LEFT
        if template.compact:
            size -= 2 if name == "title" else 0.5
            leading -= 2
            after -= 2
            before = max(0, before - 2)
        return ParagraphStyle(
            name, fontName="ResumeSansBold" if bold else "ResumeSans",
            bulletFontName="ResumeSans", fontSize=size, leading=leading, spaceBefore=before,
            spaceAfter=after, keepWithNext=keep, textColor=HexColor("#" + color),
            alignment=align, leftIndent=10 if name == "bullet" else 0,
        )

    styles = {
        "title": style("title", 22, 28, 7, bold=True, keep=True),
        "heading": style("heading", 11, 15, 4, before=8, bold=True, keep=True),
        "role": style("role", 10, 14, 3, before=3, bold=True, keep=True),
        "body": style("body", 9.5, 13, 4),
        "bullet": style("bullet", 9.5, 13, 3),
    }
    if template.banded_title:
        title = styles["title"]
        title.textColor = HexColor("#" + WHITE)
        title.backColor = HexColor("#" + template.accent)
        title.borderPadding = (6, 11, 6, 11)
        title.leftIndent = title.rightIndent = 11
        title.spaceAfter = 14
    if template.section_rule:
        styles["heading"].spaceBefore = 12
        if template.section_rule == "left":
            styles["heading"].leftIndent = 9
    output = BytesIO()
    document = SimpleDocTemplate(
        output, pagesize=A4,
        leftMargin=42 if template.compact else 54,
        rightMargin=42 if template.compact else 54,
        topMargin=36 if template.compact else 47,
        bottomMargin=36 if template.compact else 47,
        title="Resume",
    )
    paragraphs = []
    for kind, content in resume_lines(text):
        paragraph_type = RuledPdfHeading if kind == "heading" and template.section_rule else PdfParagraph
        paragraphs.append(
            paragraph_type(escape(content), styles[kind], bulletText="•" if kind == "bullet" else None)
        )
    document.build(paragraphs)
    return output.getvalue()
