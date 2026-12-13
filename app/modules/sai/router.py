"""SAI module router. The only HTTP entry point of this ticket:
POST /api/sai/proposals/{id}/export?format=docx|pdf
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Response
from sqlalchemy.orm import Session

from app.db import session_scope
from .service import export_proposal

router = APIRouter(prefix="/api/sai", tags=["sai"])


@router.post("/proposals/{proposal_id}/export")
def export_proposal_route(
    proposal_id: str,
    format: Literal["docx", "pdf"] = "pdf",
) -> Response:
    """Export an approved proposal as docx or pdf.

    409 REVIEW_REQUIRED when the proposal is not approved; 422 with the
    failing reason codes when the pre-export checklist fails. The file bytes
    carry proposal_no and the export time in the footer.
    """
    with session_scope() as session:
        content, media_type, meta = export_proposal(session, proposal_id, format)
        filename = f"{meta['proposal_no']}.{format}"
        return Response(
            content=content,
            media_type=media_type,
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "X-Proposal-No": str(meta["proposal_no"]),
                "X-Exported-At": str(meta["exported_at"]),
            },
        )
