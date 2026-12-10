from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.db.session import get_db
from app.models.tables import Incident

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/alertmanager")
async def alertmanager(payload: dict[str, object], db: AsyncSession = Depends(get_db)) -> dict[str, int]:
    alerts = payload.get("alerts", [])
    alert = alerts[0] if isinstance(alerts, list) and alerts else payload
    labels = alert.get("labels", {}) if isinstance(alert, dict) else {}
    if not isinstance(labels, dict):
        labels = {}
    incident = Incident(
        title=str(alert.get("annotations", {}).get("summary", "Alertmanager incident")) if isinstance(alert, dict) else "Alertmanager incident",
        namespace=str(labels.get("namespace", "default")),
        workload=str(labels.get("workload", labels.get("pod", ""))),
        severity=str(labels.get("severity", "medium")),
    )
    db.add(incident)
    await db.flush()
    await write_audit(db, "alertmanager", "incident.detected", incident.id, [], "incident created")
    await db.commit()
    return {"incident_id": incident.id}
