from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.core.security import require_role
from app.db.session import get_db
from app.models.tables import Approval, Remediation, User

router = APIRouter(prefix="/remediations", tags=["remediations"])


class ApprovalRequest(BaseModel):
    comment: str = ""


@router.post("/{remediation_id}/approve")
async def approve(
    remediation_id: int,
    payload: ApprovalRequest,
    db: AsyncSession = Depends(get_db),
    approver: User = Depends(require_role("approver")),
) -> dict[str, str]:
    remediation = await db.get(Remediation, remediation_id)
    if remediation is None:
        raise HTTPException(404, "Remediation not found")
    if remediation.status != "pending_approval":
        raise HTTPException(409, "Remediation is not pending approval")
    approval = Approval(
        remediation_id=remediation.id,
        approver_id=approver.id,
        approved=True,
        comment=payload.comment,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
    )
    db.add(approval)
    remediation.status = "approved"
    await write_audit(db, approver.username, "remediation.approved", remediation.incident_id, [], "approved")
    await db.commit()
    return {"status": "approved"}


@router.post("/{remediation_id}/reject")
async def reject(
    remediation_id: int,
    payload: ApprovalRequest,
    db: AsyncSession = Depends(get_db),
    approver: User = Depends(require_role("approver")),
) -> dict[str, str]:
    remediation = await db.get(Remediation, remediation_id)
    if remediation is None:
        raise HTTPException(404, "Remediation not found")
    remediation.status = "rejected"
    await write_audit(db, approver.username, "remediation.rejected", remediation.incident_id, [], payload.comment)
    await db.commit()
    return {"status": "rejected"}
