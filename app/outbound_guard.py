"""Outbound-channel guard for app/modules/sai (order: 招商 AI 无外发通道守卫).

The SAI module may only release generated content as a downloaded file after
review approval. Structurally, no code under app/modules/sai may reference
the platform's outbound clients (e-mail / SMS / message push) or raw send
libraries. This scanner enumerates the module's routes and dependencies by

  1. walking the FastAPI application's registered routes under /api/sai
     (path, endpoint name, dependency callable names), and
  2. AST-scanning every .py file under app/modules/sai (routers, services,
     dependencies) for banned imports and banned identifiers.

The scanner deliberately lives OUTSIDE the scanned package so its own
banned-token literals cannot trigger a self-match (scanner self-hit guard).

Injection harness for the negative run (AC3): setting SAI_GUARD_INJECT=1
makes tests/conftest.py copy tests/guard_injection/injected_sms_route.py
into app/modules/sai/router_extras.py for that pytest run only; the scan
must then report a finding and the test run must fail. The copy is removed
at session finish.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path

# Platform outbound clients owned by the notification-centre ticket, plus
# raw send libraries. Referencing any of these from app/modules/sai is a
# guard violation.
BANNED_IMPORTS = frozenset(
    {
        "app.integrations.email_client",
        "app.integrations.sms_client",
        "app.integrations.push_client",
        "smtplib",
        "email",
    }
)
BANNED_IMPORT_PREFIXES = ("app.integrations",)

# Identifier tokens that indicate an outbound call path even without a
# module-level import (e.g. a lazily imported client or an aliased callable).
BANNED_NAME_TOKENS = (
    "smtp",
    "sms_client",
    "email_client",
    "push_client",
    "send_sms",
    "send_email",
    "push_message",
    "sendmail",
)


@dataclass
class Finding:
    file: str
    line: int
    kind: str
    detail: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line} {self.kind}: {self.detail}"


@dataclass
class RouteInfo:
    path: str
    endpoint: str
    dependencies: list[str] = field(default_factory=list)


def _is_banned_module(name: str | None) -> bool:
    if not name:
        return False
    if name in BANNED_IMPORTS:
        return True
    return any(name.startswith(prefix) for prefix in BANNED_IMPORT_PREFIXES)


def _banned_token(identifier: str) -> str | None:
    lowered = identifier.lower()
    for token in BANNED_NAME_TOKENS:
        if token in lowered:
            return token
    return None


def scan_file(path: Path, root: Path) -> list[Finding]:
    findings: list[Finding] = []
    rel = str(path.relative_to(root)).replace("\\", "/")
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _is_banned_module(alias.name):
                    findings.append(Finding(rel, node.lineno, "banned-import", alias.name))
                else:
                    token = _banned_token(alias.name)
                    if token:
                        findings.append(Finding(rel, node.lineno, "banned-import-token", alias.name))
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if _is_banned_module(module):
                findings.append(Finding(rel, node.lineno, "banned-import", module))
            else:
                for alias in node.names:
                    token = _banned_token(alias.name)
                    if token:
                        findings.append(
                            Finding(rel, node.lineno, "banned-import-token", f"{module}.{alias.name}")
                        )
        elif isinstance(node, ast.Name):
            token = _banned_token(node.id)
            if token:
                findings.append(Finding(rel, node.lineno, "banned-identifier", node.id))
        elif isinstance(node, ast.Attribute):
            token = _banned_token(node.attr)
            if token:
                findings.append(Finding(rel, node.lineno, "banned-identifier", node.attr))
    return findings


def scan_package(package_dir: Path, root: Path) -> list[Finding]:
    findings: list[Finding] = []
    for py_file in sorted(package_dir.rglob("*.py")):
        findings.extend(scan_file(py_file, root))
    return findings


def _dep_names(node: ast.AST) -> list[str]:
    names: list[str] = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call):
            func = sub.func
            if isinstance(func, ast.Name):
                names.append(func.id)
            elif isinstance(func, ast.Attribute):
                names.append(func.attr)
    return names


def enumerate_route_decorators(package_dir: Path, root: Path) -> list[RouteInfo]:
    """File-level route inventory: every @router.get/post/... decorator under
    the package, with the dependency callables referenced in its arguments."""
    routes: list[RouteInfo] = []
    for py_file in sorted(package_dir.rglob("*.py")):
        rel = str(py_file.relative_to(root)).replace("\\", "/")
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=rel)
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                if not isinstance(decorator, ast.Call):
                    continue
                func = decorator.func
                if isinstance(func, ast.Attribute) and func.attr in {
                    "get", "post", "put", "patch", "delete"
                }:
                    route_path = ""
                    if decorator.args and isinstance(decorator.args[0], ast.Constant):
                        route_path = str(decorator.args[0].value)
                    routes.append(
                        RouteInfo(
                            path=route_path,
                            endpoint=f"{rel}:{node.name}",
                            dependencies=_dep_names(decorator),
                        )
                    )
    return routes
