import asyncio
import hashlib
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import async_session
from app.models.tables import Anomaly, EvidenceItem, Hypothesis, Incident, User


async def seed() -> None:
    if not settings.admin_password:
        raise RuntimeError("ADMIN_PASSWORD must be set before seeding the administrator.")
    async with async_session() as db:
        admin = await db.scalar(select(User).where(User.username == "admin"))
        if admin is None:
            db.add(
                User(
                    username="admin",
                    password_hash=hash_password(settings.admin_password),
                    role="admin",
                    must_change_password=True,
                )
            )
        if settings.demo_mode:
            await _seed_demo_incident(db)
        await db.commit()


async def _seed_demo_incident(db: AsyncSession) -> None:
    title = "[DEMO] Checkout deployment memory pressure"
    exists = await db.scalar(select(Incident).where(Incident.title == title))
    if exists is not None:
        return
    now = datetime.now(UTC)
    incident = Incident(
        title=title,
        cluster="demo-cluster",
        namespace="demo",
        workload="checkout",
        severity="medium",
        status="analysed",
    )
    db.add(incident)
    await db.flush()
    evidence = (
        ("E1", "metric", "Memory usage reached 92% of the container limit."),
        ("E2", "event", "Pod checkout-6dbd7c7d8f-x2n8p was restarted after OOMKilled."),
        ("E3", "log", "Application reported allocation failures before the restart."),
    )
    for evidence_id, source, summary in evidence:
        db.add(
            EvidenceItem(
                incident_id=incident.id,
                evidence_id=evidence_id,
                source=source,
                timestamp=now,
                summary=summary,
                raw_excerpt=summary,
                content_hash=hashlib.sha256(summary.encode()).hexdigest(),
            )
        )
    db.add(
        Anomaly(
            incident_id=incident.id,
            score=0.91,
            features={"memory_percent": 92, "restarts": 1},
            source="demo",
        )
    )
    db.add(
        Hypothesis(
            incident_id=incident.id,
            cause="Container memory limit was insufficient for the workload.",
            confidence=0.86,
            evidence_ids=["E1", "E2", "E3"],
            reasoning="Memory pressure, an OOMKilled event, and allocation failures align.",
            suggested_action="Review memory requests and limits before proposing a change.",
        )
    )


if __name__ == "__main__":
    asyncio.run(seed())
