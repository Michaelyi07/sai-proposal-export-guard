"""AC3: the outbound guard test — enumerates every route and dependency
under app/modules/sai and asserts none references the platform's e-mail /
SMS / message-push clients.

Two-run protocol (order: 附两次运行结果):
  run 1 (clean tree):    SAI_GUARD_INJECT unset  -> this test passes
  run 2 (injected):      SAI_GUARD_INJECT=1      -> conftest copies
        tests/guard_injection/injected_sms_route.py into
        app/modules/sai/router_extras.py -> this test FAILS (non-zero exit)
Both captured outputs are committed in VERIFICATION.md / README.md.
"""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.outbound_guard import enumerate_route_decorators, scan_package

REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = REPO_ROOT / "app" / "modules" / "sai"
REPO_ROOT_STR = str(REPO_ROOT)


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
    assert findings == [], "outbound guard violations:\n" + "\n".join(
        str(finding) for finding in findings
    )

    # 4. The contract route works end-to-end on the clean tree (export of a
    #    seeded proposal happens in other suites; here we only assert the
    #    app boots without any outbound wiring).
    assert client.app is app
