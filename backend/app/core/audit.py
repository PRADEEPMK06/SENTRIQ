from collections.abc import Iterable

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tables import AuditLog


async def write_audit(
    db: AsyncSession,
    actor: str,
    action: str,
    incident_id: int | None,
    evidence_ids: Iterable[str],
    outcome: str,
) -> AuditLog:
    row = AuditLog(
        actor=actor,
        action=action,
        incident_id=incident_id,
        evidence_ids=list(evidence_ids),
        outcome=outcome,
    )
    db.add(row)
    await db.flush()
    return row
