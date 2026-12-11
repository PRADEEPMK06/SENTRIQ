from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit import write_audit
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.tables import Incident

router = APIRouter(prefix="/incidents", tags=["incidents"])


@router.get("")
async def list_incidents(
    db: AsyncSession = Depends(get_db),
    _user=Depends(get_current_user),
) -> list[dict[str, object]]:
    rows = (await db.execute(select(Incident).order_by(Incident.id.desc()))).scalars().all()
    return [
        {
            "id": r.id,
            "title": r.title,
            "severity": r.severity,
            "status": r.status,
            "namespace": r.namespace,
            "workload": r.workload,
            "occurrence_count": r.occurrence_count,
            "last_seen": r.last_seen.isoformat() if r.last_seen else None,
        }
        for r in rows
    ]


@router.get("/{incident_id}")
async def incident_detail(
    incident_id: int,
    db: AsyncSession = Depends(get_db),
    _user=Depends(get_current_user),
) -> dict[str, object]:
    row = await db.scalar(
        select(Incident)
        .where(Incident.id == incident_id)
        .options(
            selectinload(Incident.anomalies),
            selectinload(Incident.evidence),
            selectinload(Incident.hypotheses),
        )
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    await write_audit(db, "system", "incident.view", row.id, [], "returned")
    await db.commit()
    return {
        "id": row.id,
        "title": row.title,
        "status": row.status,
        "severity": row.severity,
        "namespace": row.namespace,
        "workload": row.workload,
        "summary": row.summary,
        "occurrence_count": row.occurrence_count,
        "last_seen": row.last_seen.isoformat() if row.last_seen else None,
        "evidence": [
            {
                "id": e.evidence_id,
                "source": e.source,
                "summary": e.summary,
                "excerpt": e.raw_excerpt,
                "timestamp": e.timestamp.isoformat(),
            }
            for e in sorted(row.evidence, key=lambda item: item.timestamp)
        ],
        "hypotheses": [
            {
                "cause": h.cause,
                "confidence": h.confidence,
                "evidence_ids": h.evidence_ids,
                "reasoning": h.reasoning,
                "suggested_action": h.suggested_action,
            }
            for h in sorted(row.hypotheses, key=lambda item: -item.confidence)
        ],
    }
