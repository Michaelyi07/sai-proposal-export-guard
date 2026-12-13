"""Shared pytest fixtures.

Database: a real PostgreSQL 16 instance (the programme's mandated stack).
The connection string comes from TEST_DATABASE_URL (set in the test
environment; the default below points at the local test cluster started
per README — trust auth, no credentials). Alembic migrations are applied
with `alembic upgrade head` before any test runs (no create_all bypass).

Outbound-guard injection harness (AC3 negative run): set SAI_GUARD_INJECT=1
to copy tests/guard_injection/injected_sms_route.py into
app/modules/sai/router_extras.py for that pytest session; the copy is
removed at session finish, so the committed tree stays clean.
"""

from __future__ import annotations

import json
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres@127.0.0.1:5434/sai2642_test",
)
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.modules.sai.models import (  # noqa: E402
    ExportLog,
    MembershipBenefit,
    Proposal,
    Quote,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = REPO_ROOT / "app" / "modules" / "sai"
INJECTION_SOURCE = Path(__file__).resolve().parent / "guard_injection" / "injected_sms_route.py"
INJECTION_TARGET = PACKAGE_DIR / "router_extras.py"

_org = "11111111-1111-1111-1111-111111111111"
_site = "22222222-2222-2222-2222-222222222222"
_user = "33333333-3333-3333-3333-333333333333"


def pytest_sessionstart(session: pytest.Session) -> None:
    if os.environ.get("SAI_GUARD_INJECT") == "1":
        INJECTION_SOURCE.read_text(encoding="utf-8")
        shutil.copy(INJECTION_SOURCE, INJECTION_TARGET)


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    if INJECTION_TARGET.exists():
        INJECTION_TARGET.unlink()


def _apply_migrations() -> None:
    alembic_cfg = Config(str(REPO_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(REPO_ROOT / "alembic"))
    command.upgrade(alembic_cfg, "head")


@pytest.fixture(scope="session")
def migrated_database():
    _apply_migrations()
    yield


@pytest.fixture()
def clean_tables(migrated_database):
    yield
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE sai_export_logs, sai_proposals, sai_quotes,"
                " sai_membership_benefits CASCADE"
            )
        )


@pytest.fixture()
def client():
    return TestClient(create_app())


def _add_quote(session, *, status: str = "approved", voided: bool = False, calc: str | None = None) -> Quote:
    lines = json.loads(calc) if calc else [dict(line) for line in DEFAULT_QUOTE_LINES]
    quote = Quote(
        org_id=_org,
        site_id=_site,
        created_by=_user,
        quote_no=f"Q-{uuid.uuid4().hex[:8]}",
        status=status,
        voided_at=datetime.now(timezone.utc) if voided else None,
        sai_quote_calc=json.dumps(lines),
    )
    session.add(quote)
    return quote


def _add_benefit(session, *, status: str = "published") -> MembershipBenefit:
    benefit = MembershipBenefit(
        org_id=_org,
        site_id=_site,
        created_by=_user,
        benefit_no=f"B-{uuid.uuid4().hex[:8]}",
        title="Boardroom access",
        status=status,
        payload=json.dumps({"summary": "Quarterly boardroom access", "terms": "Subject to member tier"}),
    )
    session.add(benefit)
    return benefit


DEFAULT_QUOTE_LINES: list[dict[str, object]] = [
    {"item": "Discovery workshop", "qty": 2, "unit_price_cents": 1500000, "amount_cents": 3000000},
    {"item": "System integration", "qty": 1, "unit_price_cents": 5000000, "amount_cents": 5000000},
]


def _chapters(
    *,
    claims_verified: bool = True,
    human_filled: bool = True,
    quote_lines: list[dict[str, object]] | None = None,
) -> str:
    chapter7: dict[str, object] = {
        "chapter_no": 7,
        "title": "Price Quote",
        "kind": "human",
        "required": True,
        "content": "Rendered from the approved quote.",
    }
    if quote_lines is not None:
        # Snapshot embedded in the proposal at approval time; the export's
        # amount-source comparison checks it against the quote's current
        # sai_quote_calc.
        chapter7["quote_lines"] = quote_lines
    return json.dumps(
        [
            {
                "chapter_no": 1,
                "title": "Executive Summary",
                "kind": "ai",
                "content": "AI drafted summary.",
                "claims_needing_check": [
                    {"claim": "Market size statement", "verified": claims_verified}
                ],
            },
            {
                "chapter_no": 2,
                "title": "Implementation Plan",
                "kind": "human",
                "required": True,
                "content": "Filled by the account manager." if human_filled else "",
            },
            chapter7,
        ]
    )


def seed_proposal(
    session,
    *,
    status: str = "approved",
    claims_verified: bool = True,
    human_filled: bool = True,
    quote_status: str = "approved",
    quote_voided: bool = False,
    benefit_status: str = "published",
    with_quote: bool = True,
    with_benefit: bool = True,
    quote_calc: str | None = None,
    quote_lines: list[dict[str, object]] | None = None,
) -> Proposal:
    quote = _add_quote(session, status=quote_status, voided=quote_voided, calc=quote_calc) if with_quote else None
    benefit = _add_benefit(session, status=benefit_status) if with_benefit else None
    session.flush()
    proposal = Proposal(
        org_id=_org,
        site_id=_site,
        created_by=_user,
        proposal_no=f"P-{uuid.uuid4().hex[:8]}",
        title="Vendor Onboarding Proposal",
        status=status,
        chapters=_chapters(
            claims_verified=claims_verified,
            human_filled=human_filled,
            quote_lines=quote_lines if quote_lines is not None else DEFAULT_QUOTE_LINES,
        ),
        quote_id=quote.id if quote is not None else None,
        benefit_id=benefit.id if benefit is not None else None,
    )
    session.add(proposal)
    session.commit()
    return proposal


def get_proposal_id(session, proposal: Proposal) -> str:
    return str(proposal.id)
