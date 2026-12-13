"""AC1: exporting an unapproved proposal returns 409 REVIEW_REQUIRED."""

from __future__ import annotations

from sqlalchemy.orm import Session

from tests.conftest import get_proposal_id, seed_proposal
from app.modules.sai.models import Proposal


def test_unapproved_export_returns_409_review_required(client, clean_tables):
    from app.db import SessionLocal

    session: Session = SessionLocal()
    try:
        proposal = seed_proposal(session, status="drafting")
        proposal_id = get_proposal_id(session, proposal)
        assert session.get(Proposal, proposal.id).status == "drafting"
    finally:
        session.close()

    response = client.post(f"/api/sai/proposals/{proposal_id}/export?format=pdf")

    assert response.status_code == 409
    body = response.json()
    assert body["detail"]["code"] == "REVIEW_REQUIRED"


def test_pending_review_export_returns_409(client, clean_tables):
    from app.db import SessionLocal

    session: Session = SessionLocal()
    try:
        proposal = seed_proposal(session, status="pending_review")
        proposal_id = get_proposal_id(session, proposal)
    finally:
        session.close()

    response = client.post(f"/api/sai/proposals/{proposal_id}/export?format=docx")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "REVIEW_REQUIRED"


def test_soft_deleted_proposal_is_invisible(client):
    """A soft-deleted proposal no longer exists for the API (unified
    conventions: soft delete) -> 404, it can never be exported."""
    import datetime as dt

    from app.db import SessionLocal

    session: Session = SessionLocal()
    try:
        proposal = seed_proposal(session, status="approved")
        proposal.deleted_at = dt.datetime.now(dt.timezone.utc)
        session.commit()
        proposal_id = get_proposal_id(session, proposal)
    finally:
        session.close()

    response = client.post(f"/api/sai/proposals/{proposal_id}/export?format=pdf")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "NOT_FOUND"


def test_unknown_proposal_returns_404(client, clean_tables):
    response = client.post("/api/sai/proposals/00000000-0000-0000-0000-000000000000/export?format=pdf")
    assert response.status_code == 404
