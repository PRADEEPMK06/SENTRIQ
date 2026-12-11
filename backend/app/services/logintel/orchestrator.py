"""Scan loop: collect -> detect -> correlate -> persist, with incident de-duplication.

One recurring problem (same namespace/workload/root cause) maps to one incident. Repeat
sightings bump a counter instead of creating duplicates; an incident that stops appearing for
several scans is marked recovered.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.audit import write_audit
from app.core.config import Settings, settings
from app.models.tables import Anomaly, EvidenceItem, Hypothesis, Incident
from app.services.logintel.collector import KubePodCollector, SnapshotSource
from app.services.logintel.rca import Diagnosis, diagnose

logger = logging.getLogger(__name__)
OPEN_STATUSES = ("detected", "analysed", "proposed", "approved", "executing", "verifying")


@dataclass
class ScanResult:
    started_at: datetime
    finished_at: datetime | None = None
    pods_scanned: int = 0
    created: list[int] = field(default_factory=list)
    updated: list[int] = field(default_factory=list)
    recovered: list[int] = field(default_factory=list)
    error: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "started_at": self.started_at.isoformat(),
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "pods_scanned": self.pods_scanned,
            "created": self.created,
            "updated": self.updated,
            "recovered": self.recovered,
            "error": self.error,
        }


async def _persist_new(db: AsyncSession, diagnosis: Diagnosis, now: datetime) -> Incident:
    incident = Incident(
        title=diagnosis.title[:255],
        namespace=diagnosis.namespace,
        workload=diagnosis.workload,
        severity=diagnosis.severity,
        status="analysed",
        fingerprint=diagnosis.fingerprint,
        summary=diagnosis.summary,
        last_seen=now,
    )
    db.add(incident)
    await db.flush()
    await write_audit(db, "scanner", "incident.detected", incident.id, [],
                      f"detected in pod {diagnosis.pod}")
    for item in diagnosis.evidence:
        db.add(EvidenceItem(
            incident_id=incident.id, evidence_id=item.id, source=item.source,
            timestamp=item.timestamp, summary=item.summary,
            raw_excerpt=item.raw_excerpt, content_hash=item.content_hash,
        ))
    for hypothesis in diagnosis.hypotheses:
        db.add(Hypothesis(
            incident_id=incident.id, cause=hypothesis.cause, confidence=hypothesis.confidence,
            evidence_ids=hypothesis.evidence_ids,
            reasoning=hypothesis.reasoning + (f" Runbook: {hypothesis.runbook}." if hypothesis.runbook else ""),
            suggested_action=hypothesis.suggested_action,
        ))
    db.add(Anomaly(incident_id=incident.id, score=diagnosis.score,
                   features={"top_templates": diagnosis.top_templates, "pod": diagnosis.pod},
                   source="rules"))
    await write_audit(db, "analyst", "incident.analysed", incident.id,
                      [e.id for e in diagnosis.evidence], "rule-based diagnosis")
    return incident


async def scan_once(
    session_factory: async_sessionmaker[AsyncSession],
    source: SnapshotSource,
    config: Settings = settings,
) -> ScanResult:
    """Run one full scan and persist the outcome. Never raises on collection errors."""
    result = ScanResult(started_at=datetime.now(UTC))
    try:
        snapshots = await source.collect()
    except Exception as exc:  # noqa: BLE001 - surfaced in scan status
        logger.warning("scan collection failed: %s", exc)
        result.error = str(exc)[:300]
        result.finished_at = datetime.now(UTC)
        return result
    result.pods_scanned = len(snapshots)
    now = datetime.now(UTC)
    diagnoses = [d for snap in snapshots if (d := diagnose(snap, now)) is not None]
    seen = {d.fingerprint for d in diagnoses}
    scanned_workloads = {(s["namespace"], s.get("workload") or s["pod"]) for s in snapshots}

    async with session_factory() as db:
        for diagnosis in diagnoses:
            existing = await db.scalar(
                select(Incident).where(
                    Incident.fingerprint == diagnosis.fingerprint,
                    Incident.status.in_(OPEN_STATUSES),
                )
            )
            if existing is None:
                incident = await _persist_new(db, diagnosis, now)
                result.created.append(incident.id)
            else:
                existing.occurrence_count += 1
                existing.quiet_scans = 0
                existing.last_seen = now
                if existing.id not in result.updated:
                    result.updated.append(existing.id)

        open_incidents = (await db.scalars(
            select(Incident).where(Incident.status.in_(OPEN_STATUSES), Incident.fingerprint.is_not(None))
        )).all()
        for incident in open_incidents:
            if incident.fingerprint in seen or (incident.namespace, incident.workload) not in scanned_workloads:
                continue
            incident.quiet_scans += 1
            if incident.quiet_scans >= config.scan_recovery_scans:
                incident.status = "recovered"
                incident.closed_reason = (
                    f"Signals cleared for {config.scan_recovery_scans} consecutive scans"
                )
                await write_audit(db, "scanner", "incident.auto_recovered", incident.id, [],
                                  incident.closed_reason)
                result.recovered.append(incident.id)
        await db.commit()
    result.finished_at = datetime.now(UTC)
    return result


class ScanLoop:
    """Background scheduler that runs scan_once on an interval."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession], source: SnapshotSource | None = None,
                 config: Settings = settings) -> None:
        self.session_factory = session_factory
        self.source = source or KubePodCollector(config)
        self.config = config
        self.last_result: ScanResult | None = None
        self.running = False
        self._task: asyncio.Task[None] | None = None
        self._lock = asyncio.Lock()

    async def run_now(self) -> ScanResult:
        async with self._lock:
            self.last_result = await scan_once(self.session_factory, self.source, self.config)
            return self.last_result

    async def _loop(self) -> None:
        while True:
            try:
                await self.run_now()
            except Exception:
                logger.exception("scan loop iteration failed")
            await asyncio.sleep(max(5, self.config.scan_interval_seconds))

    def start(self) -> None:
        if self._task is None:
            self.running = True
            self._task = asyncio.create_task(self._loop(), name="sentriq-scan-loop")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
            self.running = False

    def status(self) -> dict[str, Any]:
        return {
            "enabled": self.config.scan_enabled,
            "running": self.running,
            "interval_seconds": self.config.scan_interval_seconds,
            "last_scan": self.last_result.as_dict() if self.last_result else None,
        }
