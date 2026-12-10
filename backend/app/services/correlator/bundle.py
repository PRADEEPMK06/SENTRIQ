import hashlib
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Literal


@dataclass(frozen=True)
class EvidenceItem:
    id: str
    source: Literal["metric", "log", "event"]
    timestamp: datetime
    summary: str
    raw_excerpt: str
    content_hash: str


def build_bundle(
    metrics: dict[str, list[object]],
    logs: list[str],
    events: list[dict[str, object]],
    window_start: datetime,
    window_end: datetime,
) -> list[EvidenceItem]:
    del window_start, window_end
    items: list[EvidenceItem] = []

    def add(source: Literal["metric", "log", "event"], timestamp: datetime, summary: str, excerpt: str) -> None:
        evidence_id = f"E{len(items) + 1}"
        digest = hashlib.sha256(excerpt.encode()).hexdigest()
        items.append(EvidenceItem(evidence_id, source, timestamp, summary, excerpt, digest))

    for name, series in metrics.items():
        summary = f"{name} series for workload"
        add("metric", datetime.now(), summary, repr(series))
    for line in logs:
        add("log", datetime.now(), "Redacted workload log", line)
    for event in events:
        timestamp = event.get("timestamp")
        if not isinstance(timestamp, datetime):
            timestamp = datetime.now()
        add("event", timestamp, str(event.get("reason", "Kubernetes event")), str(event))
    return items
