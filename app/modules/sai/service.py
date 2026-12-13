"""Export orchestration: ensure_approved -> checklist -> amount-source
comparison -> render (docx|pdf) -> export log record.

Outbound guard context: everything this module produces stays in the system
as a returned file; there is no e-mail / SMS / WeChat / mini-program push
entry point anywhere under app/modules/sai (enforced by the guard test).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Protocol

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .checklist import REASON_QUOTE_AMOUNT_MISMATCH, run_export_checklist
from .models import ExportLog, MembershipBenefit, Proposal, Quote
from .ports import ReviewRequiredError, compare_amount_source, ensure_approved
from .render import QUOTE_CHAPTER_NO, RenderInput, render_docx, render_pdf, render_quote_lines

MEDIA_TYPES = {"docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "pdf": "application/pdf"}


class Clock(Protocol):
    def __call__(self) -> datetime: ...


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def load_related(session: Session, proposal: Proposal) -> tuple[Quote | None, MembershipBenefit | None]:
    quote = session.get(Quote, proposal.quote_id) if proposal.quote_id else None
    benefit = session.get(MembershipBenefit, proposal.benefit_id) if proposal.benefit_id else None
    return quote, benefit


def export_proposal(session: Session, proposal_id: str, fmt: str) -> tuple[bytes, str, dict[str, object]]:
    """Run the full export pipeline; returns (file_bytes, media_type, meta).

    Raises HTTPException(409 REVIEW_REQUIRED) when the review gate fails and
    HTTPException(422) with every failing reason code when the export
    checklist or the amount-source comparison does not pass.
    """
    proposal = session.scalar(
        select(Proposal).where(Proposal.id == proposal_id, Proposal.deleted_at.is_(None))
    )
    if proposal is None:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND"})

    try:
        ensure_approved(proposal.status, proposal.deleted_at)
    except ReviewRequiredError as exc:
        raise HTTPException(status_code=409, detail={"code": "REVIEW_REQUIRED", "reason": str(exc)}) from exc

    quote, benefit = load_related(session, proposal)
    result = run_export_checklist(proposal, quote, benefit)
    if not result.passed:
        raise HTTPException(
            status_code=422,
            detail={"code": "EXPORT_CHECKLIST_FAILED", "reasons": result.reasons},
        )

    stored_calc = quote.sai_quote_calc if quote is not None else "[]"
    # Chapter 7 renders from the approved snapshot embedded in the proposal
    # (captured from sai_quote_calc at approval time); the amount-source
    # comparison reused from the quote-export ticket then verifies the
    # snapshot still equals the quote's CURRENT sai_quote_calc before any
    # file is produced. A quote recalculated after approval aborts the
    # export with 422 quote_amount_mismatch.
    chapters = json.loads(proposal.chapters) if proposal.chapters else []
    snapshot: list[dict[str, object]] | None = None
    for chapter in chapters:
        if isinstance(chapter, dict) and chapter.get("chapter_no") == QUOTE_CHAPTER_NO:
            lines = chapter.get("quote_lines")
            if isinstance(lines, list):
                snapshot = lines
    quote_lines = snapshot if snapshot is not None else render_quote_lines(stored_calc)
    # Fallback note: a proposal without an embedded snapshot renders directly
    # from the current calc, so the comparison below is then trivially equal
    # by design (export follows the current approved calc). Every reviewed
    # proposal embeds the snapshot, which makes the comparison two-source.
    mismatches = compare_amount_source(quote_lines, stored_calc)
    if mismatches:
        raise HTTPException(
            status_code=422,
            detail={"code": "EXPORT_CHECKLIST_FAILED", "reasons": [REASON_QUOTE_AMOUNT_MISMATCH, *mismatches]},
        )

    exported_at = _utcnow()
    render = RenderInput(
        proposal_no=proposal.proposal_no,
        title=proposal.title,
        chapters=chapters,
        quote_lines=quote_lines,
        benefit_text=(benefit.payload if benefit is not None else ""),
        exported_at=exported_at,
    )
    if fmt == "docx":
        content = render_docx(render)
    elif fmt == "pdf":
        content = render_pdf(render)
    else:
        # Depth-in-defence only: the route's Literal["docx","pdf"] already
        # rejects anything else with a 422 validation error.
        raise HTTPException(status_code=422, detail={"code": "UNSUPPORTED_FORMAT", "reasons": [fmt]})

    session.add(
        ExportLog(
            org_id=proposal.org_id,
            site_id=proposal.site_id,
            created_by=proposal.created_by,
            proposal_id=proposal.id,
            proposal_no=proposal.proposal_no,
            format=fmt,
            exported_at=exported_at,
            file_size_bytes=len(content),
        )
    )
    session.commit()
    meta = {"proposal_no": proposal.proposal_no, "exported_at": exported_at.isoformat(), "format": fmt}
    return content, MEDIA_TYPES[fmt], meta
