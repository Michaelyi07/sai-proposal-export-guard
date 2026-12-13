"""AC4: parsing the exported PDF shows the footer contains proposal_no and
the export time. Also covers the docx variant and the export log record
(order: 导出文件页脚写入 proposal_no 与导出时间，导出记录写日志)."""

from __future__ import annotations

import io

import pdfplumber
from docx import Document

from app.db import SessionLocal
from app.modules.sai.models import ExportLog
from tests.conftest import get_proposal_id, seed_proposal


def _export_and_meta(client, fmt: str):
    session = SessionLocal()
    try:
        proposal = seed_proposal(session, status="approved")
        proposal_id = get_proposal_id(session, proposal)
    finally:
        session.close()
    response = client.post(f"/api/sai/proposals/{proposal_id}/export?format={fmt}")
    assert response.status_code == 200
    return response, response.headers["X-Proposal-No"], response.headers["X-Exported-At"]


def test_exported_pdf_footer_contains_proposal_no_and_export_time(client, clean_tables):
    response, proposal_no, exported_at = _export_and_meta(client, "pdf")

    with pdfplumber.open(io.BytesIO(response.content)) as pdf:
        assert len(pdf.pages) >= 1
        text = "\n".join((page.extract_text() or "") for page in pdf.pages)
    assert f"proposal_no: {proposal_no}" in text
    assert exported_at in text


def test_exported_docx_footer_contains_proposal_no_and_export_time(client, clean_tables):
    response, proposal_no, exported_at = _export_and_meta(client, "docx")

    document = Document(io.BytesIO(response.content))
    footer_text = "\n".join(p.text for p in document.sections[0].footer.paragraphs)
    assert f"proposal_no: {proposal_no}" in footer_text
    assert exported_at in footer_text


def test_pdf_quote_table_amounts_match_stored_cents(client, clean_tables):
    """Chapter 7 renders the quote from sai_quote_calc; the rendered amounts
    equal the stored 「分」 integers (3000000 -> ¥30000.00)."""
    response, _proposal_no, _exported_at = _export_and_meta(client, "pdf")
    with pdfplumber.open(io.BytesIO(response.content)) as pdf:
        text = "\n".join((page.extract_text() or "") for page in pdf.pages)
    assert "¥30000.00" in text
    assert "¥50000.00" in text


def test_every_export_writes_a_log_record(client, clean_tables):
    session = SessionLocal()
    try:
        proposal = seed_proposal(session, status="approved")
        proposal_no = proposal.proposal_no
        proposal_id = get_proposal_id(session, proposal)
    finally:
        session.close()

    before = 0
    response = client.post(f"/api/sai/proposals/{proposal_id}/export?format=pdf")
    assert response.status_code == 200

    session = SessionLocal()
    try:
        logs = session.query(ExportLog).filter(ExportLog.proposal_no == proposal_no).all()
    finally:
        session.close()
    assert len(logs) == before + 1
    record = logs[0]
    assert record.format == "pdf"
    assert record.file_size_bytes == len(response.content)
    assert record.exported_at is not None
