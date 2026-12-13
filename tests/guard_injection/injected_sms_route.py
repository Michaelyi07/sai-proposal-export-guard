"""AC3 negative-run injection: a sai route that references the platform's
SMS client. Copied into app/modules/sai/router_extras.py only while
SAI_GUARD_INJECT=1 (see tests/conftest.py); the outbound-guard scan must
report findings and the pytest run must fail.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.integrations.sms_client import send_sms

injected_router = APIRouter(prefix="/api/sai", tags=["sai"])


@injected_router.post("/proposals/{proposal_id}/notify-by-sms")
def notify_proposal_by_sms(proposal_id: str) -> dict[str, bool]:
    """DELIBERATE GUARD VIOLATION FIXTURE — sending SMS to the client from a
    sai route is exactly what the outbound guard forbids."""
    send_sms("+10000000000", f"proposal {proposal_id} is ready")
    return {"sent": True}
