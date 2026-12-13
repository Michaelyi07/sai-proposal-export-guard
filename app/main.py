"""FastAPI application factory. Mounts the SAI module router.

Outbound guard scope: the guard test enumerates every route and dependency
under app/modules/sai (see tests/test_guard_no_outbound.py) and asserts none
references the platform's outbound clients (app/integrations.*).
"""

from __future__ import annotations

from fastapi import FastAPI

from app.modules.sai.router import router as sai_router


def create_app() -> FastAPI:
    application = FastAPI(title="Member Space Platform - SAI proposal export")
    application.include_router(sai_router)
    return application


app = create_app()
