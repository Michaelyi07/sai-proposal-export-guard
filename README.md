# Member Space Platform — SAI Proposal Export Pre-Check & Outbound Guard

Part of the member space platform programme (SAI proposal export module). Implements:

- `POST /api/sai/proposals/{id}/export?format=docx|pdf` — hard pre-condition
  `status=approved` via `ensure_approved` (409 REVIEW_REQUIRED otherwise);
- the pre-export checklist with reason codes `claims_unchecked`,
  `human_section_missing`, `quote_voided`, `benefit_unpublished` — all
  failing reasons returned together as 422;
- chapter 7's price table filled from the approved quote's `sai_quote_calc`
  with the amount-source comparison reused from the quote-export rule
  (rendered figures must equal the stored integer 「分」 values);
- file footer carrying `proposal_no` and the export time (docx footer
  paragraph + PDF page footer); an export-log record per successful call;
- the outbound guard test: everything the SAI module generates may leave the
  system only as a file after review approval — the module has no entry
  point that sends e-mail, SMS, WeChat or mini-program messages to clients.

Stack: Python 3.13 / FastAPI / SQLAlchemy 2 / Alembic / PostgreSQL 16.
No third-party SDK sends data anywhere; document rendering uses offline
libraries (python-docx, reportlab) and pdfplumber for footer verification.

## Repository layout

```
app/
  main.py                     # FastAPI app factory (mounts the SAI router)
  db.py                       # engine/session; DATABASE_URL from environment only
  outbound_guard.py           # route/dependency enumerator + AST scanner (outside the scanned package)
  integrations/               # platform e-mail/SMS/push client stubs (other tickets; banned inside sai)
  modules/sai/
    models.py                 # SQLAlchemy 2 models with the seven unified columns
    ports.py                  # ensure_approved + amount-source comparison stubs (integration points)
    checklist.py              # the four reason codes, all reasons together
    render.py                 # docx/pdf rendering, chapter 7 quote table, footer
    service.py                # export pipeline + export log
    router.py                 # POST /api/sai/proposals/{id}/export
alembic/                      # migration 0001 mirrors the unified columns one-for-one
tests/
  guard_injection/            # the deliberate SMS-client route used by the negative run
  test_export_409.py          # AC1
  test_export_422.py          # AC2 + every reason code + all-together case
  test_export_footer.py       # AC4 (pdfplumber) + docx footer + export log
  test_guard_no_outbound.py   # AC3 clean run (fails under SAI_GUARD_INJECT=1)
  conftest.py                 # PG16 fixtures, alembic upgrade head, injection harness
```

## Run and test

Requirements: Python 3.11+ (verified 3.13.14), a reachable PostgreSQL 16
instance, and the packages in requirements.txt.

```bash
python -m venv <venv-dir>
<venv-dir>/Scripts/python.exe -m pip install -r requirements.txt
```

Start PostgreSQL 16 and create an empty database, then set the connection
string (environment only — no credentials are embedded anywhere):

```
set DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5434/sai2642_test
set TEST_DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5434/sai2642_test
```

Run the suite:

```bash
python -m pytest -q                # 17 tests
python -m pytest tests/test_guard_no_outbound.py -q          # guard, clean run
# negative run (order: intentionally referencing an SMS client must fail):
set SAI_GUARD_INJECT=1
python -m pytest tests/test_guard_no_outbound.py -q          # expected to FAIL
set SAI_GUARD_INJECT=
```

The injection harness copies tests/guard_injection/injected_sms_route.py
(a route referencing app/integrations/sms_client) into
app/modules/sai/router_extras.py for that pytest session only and removes
it afterwards, so the committed tree stays clean. Both captured runs
(clean pass + injected fail) are committed verbatim in VERIFICATION.md.

## Integration points (stubs first, per the programme convention)

| Stub | Owning ticket | Contract |
|---|---|---|
| `ports.ensure_approved` | review-queue ticket | raises `ReviewRequiredError` for any status other than `approved` (or soft-deleted rows) → 409 REVIEW_REQUIRED |
| `ports.compare_amount_source` | quote-export ticket | compares rendered lines against `sai_quote_calc` 「分」 integers; any divergence aborts the export as 422 `quote_amount_mismatch` |
| `app/integrations/{email,sms,push}_client.py` | notification-centre ticket | exist only so the guard has concrete platform clients to ban; every function raises `NotImplementedError` |

Re-pointing means swapping the port implementations in
`app/modules/sai/service.py` wiring — no sai-module code changes.

## Outbound guard in CI

`tests/test_guard_no_outbound.py` enumerates every route decorator and its
dependency callables under `app/modules/sai` and AST-scans every package
file for banned imports (`app.integrations.*`, `smtplib`, `email`) and
banned identifiers (`send_sms`, `smtp`, `*_client` tokens). Any future
contributor who wires an outbound client into the module fails the suite
before merge. The scanner lives outside the scanned package so its own
banned-token literals cannot self-trigger.

## Delivery & verification guide

Full verification evidence (environment versions, real command outputs for
the 409/422/footer suites, alembic migration application on PostgreSQL 16,
and both outbound-guard runs) is committed at VERIFICATION.md; the coverage
summary and the checklist/reason-code matrix are in VERIFICATION.md as well.
