"""Document rendering for the proposal export (docx and pdf variants).

Both formats render chapter 7's quote table from the approved quote's
sai_quote_calc (integers in 「分」) and write the footer required by the
order: proposal_no and the export time. No third-party SDK sends anything
anywhere — python-docx and reportlab are offline document libraries.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime

from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

QUOTE_CHAPTER_NO = 7
QUOTE_TABLE_TITLE = "Chapter 7 Price Quote"


@dataclass
class RenderInput:
    proposal_no: str
    title: str
    chapters: list[dict[str, object]]
    quote_lines: list[dict[str, object]]
    benefit_text: str
    exported_at: datetime


def render_quote_lines(stored_calc: str) -> list[dict[str, object]]:
    """Parse sai_quote_calc JSON into the render-ready lines (分 integers kept)."""
    lines = json.loads(stored_calc) if stored_calc else []
    return lines if isinstance(lines, list) else []


def footer_text(render: RenderInput) -> str:
    return f"proposal_no: {render.proposal_no} | exported_at: {render.exported_at.isoformat()}"


def _line_amount_display(line: dict[str, object]) -> str:
    amount_cents = int(line.get("amount_cents", 0))  # type: ignore[arg-type]
    return f"¥{amount_cents // 100}.{amount_cents % 100:02d}"


def render_docx(render: RenderInput) -> bytes:
    """Render the proposal as .docx with the contract footer."""
    document = Document()
    document.add_heading(render.title, level=1)
    for chapter in render.chapters:
        chapter_no = chapter.get("chapter_no")
        heading = document.add_heading(f"Chapter {chapter_no} {chapter.get('title', '')}", level=2)
        del heading
        content = chapter.get("content")
        if isinstance(content, str) and content.strip():
            document.add_paragraph(content)
        if int(chapter_no) == QUOTE_CHAPTER_NO:  # type: ignore[arg-type]
            document.add_paragraph(QUOTE_TABLE_TITLE)
            table = document.add_table(rows=1, cols=4)
            header = table.rows[0].cells
            for i, name in enumerate(("Item", "Qty", "Unit Price (分)", "Amount")):
                header[i].text = name
            for line in render.quote_lines:
                row = table.add_row().cells
                row[0].text = str(line.get("item", ""))
                row[1].text = str(line.get("qty", 0))
                row[2].text = str(line.get("unit_price_cents", 0))
                row[3].text = _line_amount_display(line)
    if render.benefit_text:
        document.add_heading("Appendix: Membership Benefits", level=2)
        document.add_paragraph(render.benefit_text)
    section = document.sections[0]
    section.footer.paragraphs[0].text = footer_text(render)
    return _docx_bytes(document)


def _docx_bytes(document: Document) -> bytes:
    import io

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def render_pdf(render: RenderInput) -> bytes:
    """Render the proposal as .pdf with the contract footer on every page."""
    import io

    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=A4)
    width, height = A4
    footer = footer_text(render)
    lines: list[str] = [render.title, ""]
    for chapter in render.chapters:
        lines.append(f"Chapter {chapter.get('chapter_no')} {chapter.get('title', '')}")
        content = chapter.get("content")
        if isinstance(content, str) and content.strip():
            lines.extend(content.splitlines())
        if int(chapter.get("chapter_no", 0)) == QUOTE_CHAPTER_NO:  # type: ignore[arg-type]
            lines.append(QUOTE_TABLE_TITLE)
            lines.append("Item | Qty | Unit Price (cents) | Amount")
            for line in render.quote_lines:
                lines.append(
                    f"{line.get('item', '')} | {line.get('qty', 0)} | "
                    f"{line.get('unit_price_cents', 0)} | {_line_amount_display(line)}"
                )
    if render.benefit_text:
        lines.append("Appendix: Membership Benefits")
        lines.extend(render.benefit_text.splitlines())

    y = height - 20 * mm
    for line in lines:
        if y < 30 * mm:
            _stamp_footer(canvas, width, footer)
            canvas.showPage()
            y = height - 20 * mm
        canvas.drawString(20 * mm, y, line[:110])
        y -= 6 * mm
    _stamp_footer(canvas, width, footer)
    canvas.save()
    return buffer.getvalue()


def _stamp_footer(canvas: Canvas, width: float, footer: str) -> None:
    canvas.setFont("Helvetica", 8)
    canvas.drawString(20 * mm, 12 * mm, footer[:180])
