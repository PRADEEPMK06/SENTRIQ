import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException

from app.core.security import get_current_user
from app.models.tables import User
from app.services.cluster import get_cluster_overview, get_cluster_status, get_live_pod_logs

router = APIRouter(prefix="/cluster", tags=["cluster"])
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("/status")
async def cluster_status() -> dict[str, object]:
    return await asyncio.to_thread(get_cluster_status)


@router.get("/overview")
async def cluster_overview(
    _user: CurrentUser,
) -> dict[str, object]:
    try:
        return await asyncio.to_thread(get_cluster_overview)
    except ConfigException as exc:
        raise HTTPException(status_code=503, detail="No readable Kubernetes context is configured.") from exc
    except ApiException as exc:
        status_code = 403 if exc.status == 403 else 503
        raise HTTPException(
            status_code=status_code,
            detail=f"Kubernetes overview request failed: {exc.reason or 'API error'}.",
        ) from exc


@router.get("/logs")
async def cluster_logs(
    _user: CurrentUser,
    node: Annotated[str | None, Query(min_length=1, max_length=253)] = None,
    tail_lines: Annotated[int, Query(ge=1, le=50)] = 25,
) -> dict[str, object]:
    try:
        return await asyncio.to_thread(get_live_pod_logs, node, tail_lines)
    except ConfigException as exc:
        raise HTTPException(status_code=503, detail="No readable Kubernetes context is configured.") from exc
    except ApiException as exc:
        status_code = 403 if exc.status == 403 else 503
        raise HTTPException(
            status_code=status_code,
            detail=f"Kubernetes log request failed: {exc.reason or 'API error'}.",
        ) from exc
