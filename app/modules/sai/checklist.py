"""Export pre-check checklist (order: 导出前再检查一遍 ... 422 并列出原因代码).

The four contracted reason codes, all failing reasons returned together:
- claims_unchecked: an AI chapter still has unverified entries in
  claims_needing_check
- human_section_missing: a required human-filled chapter is not filled
- quote_voided: a referenced quote is no longer approved or has been voided
- benefit_unpublished: a referenced membership benefit is no longer published
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime

from .models import MembershipBenefit, Proposal, Quote

REASON_CLAIMS_UNCHECKED = "claims_unchecked"
REASON_HUMAN_SECTION_MISSING = "human_section_missing"
REASON_QUOTE_VOIDED = "quote_voided"
REASON_BENEFIT_UNPUBLISHED = "benefit_unpublished"
REASON_QUOTE_AMOUNT_MISMATCH = "quote_amount_mismatch"

CONTRACTED_REASON_CODES = (
    REASON_CLAIMS_UNCHECKED,
    REASON_HUMAN_SECTION_MISSING,
    REASON_QUOTE_VOIDED,
    REASON_BENEFIT_UNPUBLISHED,
)


@dataclass
class ChecklistResult:
    reasons: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.reasons


def _parse_chapters(proposal: Proposal) -> list[dict[str, object]]:
    try:
        chapters = json.loads(proposal.chapters)
    except (TypeError, ValueError):
        return []
    return chapters if isinstance(chapters, list) else []


def check_claims(chapters: list[dict[str, object]]) -> bool:
    """True when every AI chapter's claims_needing_check are all verified."""
    for chapter in chapters:
        if chapter.get("kind") != "ai":
            continue
        claims = chapter.get("claims_needing_check") or []
        for claim in claims:
            if not isinstance(claim, dict) or claim.get("verified") is not True:
                return False
    return True


def check_human_sections(chapters: list[dict[str, object]]) -> bool:
    """True when every required human chapter has non-empty content."""
    for chapter in chapters:
        if chapter.get("kind") != "human" or not chapter.get("required"):
            continue
        content = chapter.get("content")
        if not isinstance(content, str) or not content.strip():
            return False
    return True


def check_quote(quote: Quote | None) -> bool:
    """True when the referenced quote exists, is approved and not voided."""
    if quote is None:
        return False
    if quote.deleted_at is not None or quote.voided_at is not None:
        return False
    return quote.status == "approved"


def check_benefit(benefit: MembershipBenefit | None) -> bool:
    """True when the referenced benefit exists, is published, not soft-deleted."""
    if benefit is None:
        return False
    if benefit.deleted_at is not None:
        return False
    return benefit.status == "published"


def run_export_checklist(
    proposal: Proposal,
    quote: Quote | None,
    benefit: MembershipBenefit | None,
    now: datetime | None = None,
) -> ChecklistResult:
    """Run all four checks and return every failing reason together."""
    del now  # reserved for future time-based rules; keeps signature stable
    chapters = _parse_chapters(proposal)
    reasons: list[str] = []
    if not check_claims(chapters):
        reasons.append(REASON_CLAIMS_UNCHECKED)
    if not check_human_sections(chapters):
        reasons.append(REASON_HUMAN_SECTION_MISSING)
    if proposal.quote_id is not None and not check_quote(quote):
        reasons.append(REASON_QUOTE_VOIDED)
    if proposal.benefit_id is not None and not check_benefit(benefit):
        reasons.append(REASON_BENEFIT_UNPUBLISHED)
    # Deterministic order matching the contract's enumeration.
    order = {code: i for i, code in enumerate(CONTRACTED_REASON_CODES)}
    reasons.sort(key=lambda r: (order.get(r, len(order)), r))
    return ChecklistResult(reasons=reasons)
