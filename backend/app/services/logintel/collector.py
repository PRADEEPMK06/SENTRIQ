"""Reads pod status, events and container logs from the Kubernetes API (read-only)."""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import UTC, datetime
from typing import Any, Protocol

from kubernetes import client
from kubernetes.client.exceptions import ApiException

from app.core.config import Settings, settings
from app.services.cluster import _new_api_client
from app.services.logintel.parser import parse_logs

logger = logging.getLogger(__name__)
_HASH_SUFFIX = re.compile(r"-[a-z0-9]{8,10}-[a-z0-9]{5}$|-[a-z0-9]{5}$|-\d+$")


class SnapshotSource(Protocol):
    async def collect(self) -> list[dict[str, Any]]: ...


def workload_name(pod: Any) -> str:
    """Best-effort workload name: app label, else the pod name without its hash suffix."""
    labels = pod.metadata.labels or {}
    for key in ("app.kubernetes.io/name", "app"):
        if labels.get(key):
            return str(labels[key])
    return _HASH_SUFFIX.sub("", pod.metadata.name)


def _status_dict(status: Any) -> dict[str, Any]:
    result = status.to_dict()
    return {
        "name": result.get("name", ""),
        "restart_count": result.get("restart_count", 0),
        "ready": result.get("ready", False),
        "state": {k: v for k, v in (result.get("state") or {}).items() if v},
        "last_state": {k: v for k, v in (result.get("last_state") or {}).items() if v},
    }


def _needs_logs(pod: Any) -> bool:
    return pod.status.phase in {"Running", "Pending", "Failed"}


class KubePodCollector:
    """Collects one snapshot per pod in the scanned namespaces."""

    def __init__(self, config: Settings = settings) -> None:
        self.config = config

    def _namespaces_excluded(self, namespace: str) -> bool:
        excluded = {n.strip() for n in self.config.scan_exclude_namespaces.split(",") if n.strip()}
        included = {n.strip() for n in self.config.scan_namespaces.split(",") if n.strip()}
        if included:
            return namespace not in included
        return namespace in excluded

    def _read_logs(self, core: client.CoreV1Api, pod: Any, container: str, previous: bool) -> str:
        try:
            return core.read_namespaced_pod_log(
                pod.metadata.name,
                pod.metadata.namespace,
                container=container,
                tail_lines=self.config.scan_log_tail_lines,
                timestamps=True,
                limit_bytes=self.config.scan_log_max_bytes,
                previous=previous,
                _request_timeout=10,
            ) or ""
        except ApiException as exc:
            if exc.status not in {400, 404}:
                logger.warning("log read failed for %s/%s: HTTP %s", pod.metadata.name, container, exc.status)
            return ""

    def _collect_sync(self) -> list[dict[str, Any]]:
        api_client = _new_api_client(self.config.kube_context)
        try:
            core = client.CoreV1Api(api_client)
            pods = core.list_pod_for_all_namespaces(limit=self.config.scan_max_pods * 4, _request_timeout=15)
            events = core.list_event_for_all_namespaces(limit=1000, _request_timeout=15)
            events_by_pod: dict[tuple[str, str], list[dict[str, Any]]] = {}
            for event in events.items:
                obj = event.involved_object
                if obj is None or obj.kind != "Pod":
                    continue
                stamp = event.last_timestamp or event.event_time or event.metadata.creation_timestamp
                events_by_pod.setdefault((obj.namespace or "", obj.name or ""), []).append({
                    "type": event.type, "reason": event.reason, "message": event.message,
                    "count": event.count or 1, "timestamp": stamp,
                })
            snapshots: list[dict[str, Any]] = []
            now = datetime.now(UTC)
            for pod in pods.items:
                if self._namespaces_excluded(pod.metadata.namespace) or pod.status.phase == "Succeeded":
                    continue
                if pod.metadata.deletion_timestamp:
                    continue
                statuses = [_status_dict(s) for s in pod.status.container_statuses or []]
                lines = []
                if _needs_logs(pod):
                    for status in statuses:
                        current = self._read_logs(core, pod, status["name"], False)
                        lines += parse_logs(current, now, container=status["name"])
                        if status["restart_count"] > 0:
                            before = self._read_logs(core, pod, status["name"], True)
                            lines += parse_logs(before, now, container=status["name"], previous=True)
                snapshots.append({
                    "namespace": pod.metadata.namespace,
                    "pod": pod.metadata.name,
                    "workload": workload_name(pod),
                    "node": pod.spec.node_name,
                    "phase": pod.status.phase,
                    "container_statuses": statuses,
                    "conditions": [c.to_dict() for c in pod.status.conditions or []],
                    "events": events_by_pod.get((pod.metadata.namespace, pod.metadata.name), []),
                    "logs": lines,
                })
                if len(snapshots) >= self.config.scan_max_pods:
                    break
            return snapshots
        finally:
            api_client.close()

    async def collect(self) -> list[dict[str, Any]]:
        return await asyncio.to_thread(self._collect_sync)
