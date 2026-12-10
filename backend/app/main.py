from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, cluster, health, incidents, remediations, webhooks
from app.core.logging import configure_logging


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(title="SENTRIQ", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(cluster.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(incidents.router, prefix="/api/v1")
    app.include_router(remediations.router, prefix="/api/v1")
    app.include_router(webhooks.router, prefix="/api/v1")
    return app


app = create_app()
