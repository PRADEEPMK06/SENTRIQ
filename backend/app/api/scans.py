from fastapi import APIRouter, Depends, HTTPException, Request

from app.core.security import get_current_user, require_role
from app.models.tables import User
from app.services.logintel.orchestrator import ScanLoop

router = APIRouter(prefix="/scans", tags=["scans"])


def _loop(request: Request) -> ScanLoop:
    loop = getattr(request.app.state, "scan_loop", None)
    if loop is None:
        raise HTTPException(status_code=503, detail="Scanner is not available in this deployment")
    return loop


@router.get("/status")
async def scan_status(request: Request, _user: User = Depends(get_current_user)) -> dict[str, object]:
    loop = getattr(request.app.state, "scan_loop", None)
    if loop is None:
        return {"enabled": False, "running": False, "interval_seconds": 0, "last_scan": None}
    return loop.status()


@router.post("/run")
async def run_scan(request: Request, _user: User = Depends(require_role("engineer", "approver"))) -> dict[str, object]:
    result = await _loop(request).run_now()
    return result.as_dict()
