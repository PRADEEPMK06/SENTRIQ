import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, cluster, health, incidents, remediations, scans, webhooks
from app.core.config import settings
from app.core.logging import configure_logging

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Start the background scanner when enabled and a kubeconfig is mounted."""
    from app.db.session import async_session
    from app.services.logintel.orchestrator import ScanLoop

    loop = ScanLoop(async_session)
    app.state.scan_loop = loop
    kubeconfig = os.environ.get("KUBECONFIG", "").strip()
    if settings.scan_enabled and kubeconfig and os.path.isfile(kubeconfig):
        loop.start()
        logger.info("scanner started (interval %ss)", settings.scan_interval_seconds)
    else:
        logger.info("scanner not started (scan_enabled=%s, kubeconfig present=%s)",
                    settings.scan_enabled, bool(kubeconfig))
    try:
        yield
    finally:
        await loop.stop()


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(title="SENTRIQ", version="0.2.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(cluster.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(incidents.router, prefix="/api/v1")
    app.include_router(remediations.router, prefix="/api/v1")
    app.include_router(scans.router, prefix="/api/v1")
    app.include_router(webhooks.router, prefix="/api/v1")
    return app


app = create_app()
