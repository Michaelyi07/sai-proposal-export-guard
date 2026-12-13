"""AC2 + checklist: 422 with every failing reason code, all reasons returned
together. Codes: claims_unchecked, human_section_missing, quote_voided,
benefit_unpublished."""

from __future__ import annotations

from app.db import SessionLocal
from tests.conftest import get_proposal_id, seed_proposal


def _export(client, session, **kwargs) -> tuple[int, dict]:
    proposal = seed_proposal(session, **kwargs)
    proposal_id = get_proposal_id(session, proposal)
    response = client.post(f"/api/sai/proposals/{proposal_id}/export?format=pdf")
    return response.status_code, response.json()


def test_voided_quote_returns_422_with_quote_voided(client, clean_tables):
    session = SessionLocal()
    try:
        status, body = _export(client, session, status="approved", quote_voided=True)
    finally:
        session.close()
    assert status == 422
    assert "quote_voided" in body["detail"]["reasons"]


def test_quote_no_longer_approved_returns_422_with_quote_voided(client, clean_tables):
    """A referenced quote that lost approved status (e.g. back to drafting)
    counts as no longer approved -> quote_voided."""
    session = SessionLocal()
    try:
        status, body = _export(
            client, session, status="approved", quote_status="drafting", quote_voided=False
        )
    finally:
        session.close()
    assert status == 422
    assert "quote_voided" in body["detail"]["reasons"]


def test_unverified_claims_return_422_with_claims_unchecked(client, clean_tables):
    session = SessionLocal()
    try:
        status, body = _export(client, session, status="approved", claims_verified=False)
    finally:
        session.close()
    assert status == 422
    assert "claims_unchecked" in body["detail"]["reasons"]


def test_missing_human_section_returns_422_with_human_section_missing(client, clean_tables):
    session = SessionLocal()
    try:
        status, body = _export(client, session, status="approved", human_filled=False)
    finally:
        session.close()
    assert status == 422
    assert "human_section_missing" in body["detail"]["reasons"]


def test_unpublished_benefit_returns_422_with_benefit_unpublished(client, clean_tables):
    session = SessionLocal()
    try:
        status, body = _export(client, session, status="approved", benefit_status="draft")
    finally:
        session.close()
    assert status == 422
    assert "benefit_unpublished" in body["detail"]["reasons"]


def test_all_violations_returned_together_in_one_422(client, clean_tables):
    """A proposal violating every checklist item gets one 422 listing all
    four contracted reason codes together."""
    session = SessionLocal()
    try:
        status, body = _export(
            client,
            session,
            status="approved",
            claims_verified=False,
            human_filled=False,
            quote_voided=True,
            benefit_status="draft",
        )
    finally:
        session.close()
    assert status == 422
    reasons = body["detail"]["reasons"]
    for code in (
        "claims_unchecked",
        "human_section_missing",
        "quote_voided",
        "benefit_unpublished",
    ):
        assert code in reasons
    assert set(reasons) == {
        "claims_unchecked",
        "human_section_missing",
        "quote_voided",
        "benefit_unpublished",
    }


def test_clean_proposal_passes_the_checklist(client, clean_tables):
    """Control case: an approved proposal with verified claims, filled human
    sections, an approved quote and a published benefit exports fine."""
    session = SessionLocal()
    try:
        proposal = seed_proposal(session, status="approved")
        proposal_id = get_proposal_id(session, proposal)
    finally:
        session.close()
    response = client.post(f"/api/sai/proposals/{proposal_id}/export?format=pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"


def test_amount_mismatch_is_detected_before_export(client, clean_tables):
    """The amount-source comparison reuses the quote-export rule: the
    approved snapshot embedded in chapter 7 must equal the quote's CURRENT
    sai_quote_calc (integers in 「分」). A quote recalculated after approval
    (stored amount 999 vs the approved 3000000) aborts the export."""
    import json

    recalculated = json.dumps(
        [
            {"item": "Discovery workshop", "qty": 2, "unit_price_cents": 1500000, "amount_cents": 999},
            {"item": "System integration", "qty": 1, "unit_price_cents": 5000000, "amount_cents": 5000000},
        ]
    )
    session = SessionLocal()
    try:
        # proposal snapshot = DEFAULT_QUOTE_LINES (approved at review time);
        # the quote's current calc has since been recalculated -> mismatch
        status, body = _export(client, session, status="approved", quote_calc=recalculated)
    finally:
        session.close()
    assert status == 422
    assert "quote_amount_mismatch" in body["detail"]["reasons"]
    assert any("3000000" in reason or "999" in reason for reason in body["detail"]["reasons"])
