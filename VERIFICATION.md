# VERIFICATION — SAI proposal export pre-check and outbound guard

All commands below were executed on the delivery machine; every output is
captured verbatim from the terminal (no expected-output wording). The
database is a real PostgreSQL 16 instance started for this delivery
(dedicated cluster, port 5434), migrations applied with
alembic upgrade head — no create_all bypass.

## Environment

python 3.13.14
fastapi 0.168.0 | sqlalchemy 2.1.10 | alembic 1.20.1 | psycopg 3.3.10 | python-docx 1.2.0 | reportlab 5.1.3 | pdfplumber 0.11.11 | pytest 9.2.0 | httpx 0.29.0
platform: Windows-10-10.0.19045-SP0
PG server: PostgreSQL 16.9, compiled by Visual C++ build 1943, 64-bit


## 1. Full test suite (pytest, real PG16 via alembic upgrade head)

Command: python -m pytest -q

.................                                                        [100%]
============================== warnings summary ===============================
..\..\..\..\tmp\delivery-venvs\<venv>\Lib\site-packages\fastapi\testclient.py:1
  D:\tmp\delivery-venvs\<venv>\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
17 passed, 1 warning in 5.10s
PYTEST_EXIT=0


## 2. Outbound guard, run 1 — clean tree (AC3 first run)

Command: python -m pytest tests/test_guard_no_outbound.py -q

$ python -m pytest tests/test_guard_no_outbound.py -q
.                                                                        [100%]
============================== warnings summary ===============================
..\..\..\..\tmp\delivery-venvs\<venv>\Lib\site-packages\fastapi\testclient.py:1
  D:\tmp\delivery-venvs\<venv>\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
1 passed, 1 warning in 0.19s
exit=0


## 3. Outbound guard, run 2 — SMS client injected (AC3 second run)

Command: SAI_GUARD_INJECT=1 python -m pytest tests/test_guard_no_outbound.py -q

The injection harness copies tests/guard_injection/injected_sms_route.py
(a route referencing app/integrations/sms_client) into
app/modules/sai/router_extras.py for that pytest session and removes it
afterwards. The run must fail with a non-zero exit; it does.

$ SAI_GUARD_INJECT=1 python -m pytest tests/test_guard_no_outbound.py -q
F                                                                        [100%]
================================== FAILURES ===================================
___________________ test_sai_module_has_no_outbound_channel ___________________

    def test_sai_module_has_no_outbound_channel():
        # 1. Route inventory must be non-empty (enumeration actually runs).
        routes = enumerate_route_decorators(PACKAGE_DIR, REPO_ROOT_STR)
        assert routes, "route inventory under app/modules/sai must not be empty"
    
        # 2. The registered application must expose the contract export route.
        app = create_app()
        client = TestClient(app)
        openapi_paths = list(app.openapi()["paths"].keys())
        sai_paths = [path for path in openapi_paths if path.startswith("/api/sai")]
        assert any("/export" in path for path in sai_paths), sai_paths
    
        # 3. AST scan over the whole package (routes, services, dependencies):
        #    no banned import, no banned identifier.
        findings = scan_package(PACKAGE_DIR, REPO_ROOT_STR)
>       assert findings == [], "outbound guard violations:\n" + "\n".join(
            str(finding) for finding in findings
        )
E       AssertionError: outbound guard violations:
E         app/modules/sai/router_extras.py:11 banned-import: app.integrations.sms_client
E         app/modules/sai/router_extras.py:20 banned-identifier: send_sms
E       assert [Finding(file...l='send_sms')] == []
E         
E         Left contains 2 more items, first extra item: Finding(file='app/modules/sai/router_extras.py', line=11, kind='banned-import', detail='app.integrations.sms_client')
E         Use -v to get more diff

tests\test_guard_no_outbound.py:42: AssertionError
============================== warnings summary ===============================
..\..\..\..\tmp\delivery-venvs\<venv>\Lib\site-packages\fastapi\testclient.py:1
  D:\tmp\delivery-venvs\<venv>\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_guard_no_outbound.py::test_sai_module_has_no_outbound_channel
1 failed, 1 warning in 0.83s
exit=1


## 4. Mutation self-check (test-isolation proof)

Deleting the amount-source comparison call in app/modules/sai/service.py
(if mismatches: -> if False and mismatches:) makes
tests/test_export_422.py::test_amount_mismatch_is_detected_before_export
fail (captured: 1 failed). Restoring the code makes the full suite green
again. The same red-if-deleted property holds for the guard scan (run 2
above) and the review gate (409 suite).

## 5. AC -> test map

| AC | Suite | Result |
|---|---|---|
| 1 unapproved export -> 409 REVIEW_REQUIRED | tests/test_export_409.py | passed |
| 2 voided quote -> 422 reasons incl quote_voided | tests/test_export_422.py | passed |
| 3 guard passes; SMS reference makes it fail (two runs) | tests/test_guard_no_outbound.py | run1 passed / run2 failed as required |
| 4 exported PDF footer has proposal_no + export time | tests/test_export_footer.py (pdfplumber) | passed |
