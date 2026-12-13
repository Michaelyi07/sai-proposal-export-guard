"""Ports (dependencies owned by other tickets) — stubs first, per the
programme convention. Integration points are documented here and in README.

1. ensure_approved: owned by the review-queue ticket. The real implementation
   will call the review service; this stub enforces the same contract the
   caller relies on: a proposal whose status is not `approved` (or that is
   soft-deleted) fails review, everything else passes.
2. QuoteExportPort.load_approved_quote + compare_amount_source: the amount
   source comparison is reused from the quote-export ticket (S?-QUOTE
   family). The stub compares rendered figures against the stored integer
   「分」 values of sai_quote_calc; both tickets share the same rule: a
   rendered figure that diverges from the stored cents value aborts the
   export. Re-pointing to the real implementation means swapping this port
   in app/modules/sai/service.py wiring.
"""

from __future__ import annotations

from dataclasses import dataclass


class ReviewRequiredError(Exception):
    """Raised by ensure_approved when the proposal is not approved."""


@dataclass
class QuoteLine:
    item: str
    qty: int
    unit_price_cents: int
    amount_cents: int


def ensure_approved(proposal_status: str, deleted_at: object = None) -> None:
    """Stub of the review-queue ticket's gate.

    Contract: only a proposal in status `approved` (not soft-deleted) may be
    exported. Anything else raises ReviewRequiredError -> HTTP 409
    REVIEW_REQUIRED.
    """
    if deleted_at is not None or proposal_status != "approved":
        raise ReviewRequiredError(f"proposal status={proposal_status!r} is not approved")


def compare_amount_source(rendered_lines: list[dict[str, object]], stored_calc: str) -> list[str]:
    """Amount-source comparison reused from the quote-export ticket.

    Compares every rendered line against the stored sai_quote_calc JSON
    (integers in 「分」). Returns a list of human-readable mismatch strings;
    an empty list means the rendered figures equal the stored amounts.
    """
    import json

    try:
        stored = json.loads(stored_calc)
    except (TypeError, ValueError):
        return ["sai_quote_calc is not valid JSON"]
    if not isinstance(stored, list):
        return ["sai_quote_calc is not a list"]
    mismatches: list[str] = []
    if len(rendered_lines) != len(stored):
        mismatches.append(
            f"line count mismatch: rendered {len(rendered_lines)} vs stored {len(stored)}"
        )
        return mismatches
    for idx, (rendered, stored_line) in enumerate(zip(rendered_lines, stored), start=1):
        for field in ("qty", "unit_price_cents", "amount_cents"):
            if rendered.get(field) != stored_line.get(field):
                mismatches.append(
                    f"line {idx} field {field}: rendered {rendered.get(field)!r}"
                    f" vs stored {stored_line.get(field)!r}"
                )
        if rendered.get("item") != stored_line.get("item"):
            mismatches.append(
                f"line {idx} field item: rendered {rendered.get('item')!r}"
                f" vs stored {stored_line.get('item')!r}"
            )
    return mismatches
