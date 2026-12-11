from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.core.config import Settings
from app.models.tables import AuditLog, EvidenceItem, Hypothesis, Incident
from app.services.logintel.orchestrator import ScanLoop, scan_once
from app.services.logintel.parser import parse_line, parse_logs, summarise_templates
from app.services.logintel.rca import diagnose
from app.services.logintel.redact import redact

NOW = datetime(2026, 12, 11, 10, 0, tzinfo=UTC)


def pod(statuses=None, events=None, logs="", workload="shop", previous_logs=""):
    lines = parse_logs(logs, NOW, container="app") + parse_logs(previous_logs, NOW, container="app", previous=True)
    return {
        "namespace": "demo", "pod": f"{workload}-abc12", "workload": workload,
        "phase": "Running", "container_statuses": statuses or [], "conditions": [],
        "events": events or [], "logs": lines,
    }


def crashloop(reason="Error", exit_code=1):
    return [{
        "name": "app", "restart_count": 5, "ready": False,
        "state": {"waiting": {"reason": "CrashLoopBackOff"}},
        "last_state": {"terminated": {"reason": reason, "exit_code": exit_code}},
    }]


def test_parse_line_handles_k8s_prefix_json_and_levels():
    stamp, level, message = parse_line("2026-12-11T10:00:01.123456789Z ERROR db down", NOW)
    assert (stamp.second, level, message) == (1, "ERROR", "ERROR db down")
    stamp, level, message = parse_line('{"ts":"2026-12-11T10:00:02Z","level":"warn","msg":"slow","error":"x"}', NOW)
    assert (stamp.second, level, message) == (2, "WARN", "slow: x")


def test_stack_trace_is_one_record_and_error_level():
    raw = (
        "2026-12-11T10:00:01Z starting\n"
        "2026-12-11T10:00:02Z Traceback (most recent call last):\n"
        '2026-12-11T10:00:02Z   File "app.py", line 3, in <module>\n'
        "2026-12-11T10:00:02Z ValueError: boom\n"
    )
    lines = parse_logs(raw, NOW)
    assert len(lines) == 2
    assert lines[1].level == "ERROR" and "ValueError" in lines[1].message


def test_templates_collapse_variable_tokens():
    raw = "\n".join(f"2026-12-11T10:00:0{i}Z ERROR timeout after {i * 100}ms calling 10.0.0.{i}:5432" for i in range(5))
    stats = summarise_templates(parse_logs(raw, NOW))
    assert len(stats) == 1 and stats[0].count == 5


def test_redaction_removes_secrets():
    text = "password=hunter2 url postgres://u:pw@db/x AKIAABCDEFGHIJKLMNOP"
    out = redact(text)
    assert "hunter2" not in out and "pw@" not in out and "AKIA" not in out


def test_healthy_pod_has_no_diagnosis():
    assert diagnose(pod(logs="2026-12-11T10:00:00Z INFO ready\n"), NOW) is None


def test_oomkilled_is_top_cause_with_valid_evidence():
    snapshot = pod(statuses=crashloop("OOMKilled", 137),
                   logs="2026-12-11T09:59:00Z java.lang.OutOfMemoryError: Java heap space\n")
    result = diagnose(snapshot, NOW)
    assert result is not None
    assert result.hypotheses[0].key == "oom_killed"
    assert result.hypotheses[0].confidence >= 0.9
    valid = {e.id for e in result.evidence}
    assert all(set(h.evidence_ids) <= valid for h in result.hypotheses)
    assert [e.timestamp for e in result.evidence] == sorted(e.timestamp for e in result.evidence)


def test_crashloop_with_connection_refused_in_previous_logs():
    snapshot = pod(statuses=crashloop(),
                   previous_logs="2026-12-11T09:58:00Z FATAL dial tcp 10.1.2.3:5432: connect: connection refused\n")
    result = diagnose(snapshot, NOW)
    assert result.hypotheses[0].key == "conn_refused"
    assert result.severity == "critical"
    assert "previous container run" in " ".join(e.summary for e in result.evidence)


def test_image_pull_backoff_without_logs():
    statuses = [{"name": "app", "restart_count": 0, "ready": False,
                 "state": {"waiting": {"reason": "ImagePullBackOff", "message": "manifest unknown"}},
                 "last_state": {}}]
    result = diagnose(pod(statuses=statuses), NOW)
    assert result.hypotheses[0].key == "image_pull"
    assert "imagePullSecrets" in result.hypotheses[0].suggested_action


def test_unknown_repeated_errors_become_low_confidence_hypothesis():
    logs = "\n".join(f"2026-12-11T10:00:0{i}Z ERROR widget {i} exploded weirdly" for i in range(4))
    result = diagnose(pod(logs=logs), NOW)
    assert result is not None and result.hypotheses[0].confidence <= 0.5


def test_secret_never_reaches_evidence():
    snapshot = pod(statuses=crashloop(),
                   previous_logs="2026-12-11T09:58:00Z ERROR password authentication failed password=s3cret\n")
    result = diagnose(snapshot, NOW)
    assert all("s3cret" not in e.raw_excerpt for e in result.evidence)


class FakeSource:
    def __init__(self, snapshots):
        self.snapshots = snapshots

    async def collect(self):
        return self.snapshots


@pytest.mark.asyncio
async def test_scan_creates_one_incident_and_dedupes(test_db):
    bad = pod(statuses=crashloop("OOMKilled", 137))
    source = FakeSource([bad])
    first = await scan_once(test_db, source)
    second = await scan_once(test_db, source)
    assert len(first.created) == 1 and second.created == [] and second.updated == first.created
    async with test_db() as db:
        incident = (await db.scalars(select(Incident))).one()
        assert incident.occurrence_count == 2 and incident.status == "analysed"
        assert (await db.scalars(select(EvidenceItem))).all()
        assert (await db.scalars(select(Hypothesis))).all()
        actions = {a.action for a in await db.scalars(select(AuditLog))}
        assert {"incident.detected", "incident.analysed"} <= actions


@pytest.mark.asyncio
async def test_incident_recovers_after_quiet_scans(test_db):
    config = Settings(scan_recovery_scans=2)
    await scan_once(test_db, FakeSource([pod(statuses=crashloop("OOMKilled", 137))]), config)
    healthy = FakeSource([pod(logs="2026-12-11T10:00:00Z INFO ok\n")])
    await scan_once(test_db, healthy, config)
    third = await scan_once(test_db, healthy, config)
    assert len(third.recovered) == 1
    async with test_db() as db:
        assert (await db.scalars(select(Incident))).one().status == "recovered"


@pytest.mark.asyncio
async def test_collection_failure_is_reported_not_raised(test_db):
    class Broken:
        async def collect(self):
            raise RuntimeError("cluster unreachable")

    result = await scan_once(test_db, Broken())
    assert "unreachable" in result.error and result.pods_scanned == 0


@pytest.mark.asyncio
async def test_scan_api_requires_auth_and_reports_status(client, test_db):
    assert (await client.get("/api/v1/scans/status")).status_code in {401, 403}
    from app.main import app
    app.state.scan_loop = ScanLoop(test_db, FakeSource([]))
    assert app.state.scan_loop.status()["last_scan"] is None
    await app.state.scan_loop.run_now()
    assert app.state.scan_loop.status()["last_scan"]["pods_scanned"] == 0


def _k8s_objects():
    from kubernetes import client as k

    meta = k.V1ObjectMeta(name="shop-7d9f8b6c5d-x2x4z", namespace="demo", labels={"app": "shop"})
    status = k.V1PodStatus(
        phase="Running",
        conditions=[],
        container_statuses=[k.V1ContainerStatus(
            name="app", image="shop:1", image_id="", ready=False, restart_count=4,
            state=k.V1ContainerState(waiting=k.V1ContainerStateWaiting(reason="CrashLoopBackOff")),
            last_state=k.V1ContainerState(
                terminated=k.V1ContainerStateTerminated(exit_code=1, reason="Error")),
        )],
    )
    pod = k.V1Pod(metadata=meta, spec=k.V1PodSpec(containers=[], node_name="n1"), status=status)
    event = k.CoreV1Event(
        metadata=k.V1ObjectMeta(name="e1", namespace="demo", creation_timestamp=NOW),
        involved_object=k.V1ObjectReference(kind="Pod", name=meta.name, namespace="demo"),
        type="Warning", reason="BackOff", message="Back-off restarting failed container",
        last_timestamp=NOW, count=9,
    )
    return pod, event


@pytest.mark.asyncio
async def test_kube_collector_builds_snapshot_from_api_objects(monkeypatch):
    from unittest.mock import MagicMock

    from app.services.logintel import collector as module

    pod, event = _k8s_objects()
    core = MagicMock()
    core.list_pod_for_all_namespaces.return_value = MagicMock(items=[pod])
    core.list_event_for_all_namespaces.return_value = MagicMock(items=[event])
    core.read_namespaced_pod_log.side_effect = lambda *a, previous=False, **kw: (
        "2026-12-11T09:00:00Z FATAL dial tcp 10.0.0.9:5432: connect: connection refused\n"
        if previous else ""
    )
    monkeypatch.setattr(module.client, "CoreV1Api", lambda _api: core)
    monkeypatch.setattr(module, "_new_api_client", lambda *_a, **_k: MagicMock())

    snapshots = await module.KubePodCollector(Settings()).collect()
    assert snapshots[0]["workload"] == "shop"
    assert snapshots[0]["events"][0]["reason"] == "BackOff"
    result = diagnose(snapshots[0], NOW)
    assert result.hypotheses[0].key == "conn_refused"


def test_collector_skips_excluded_namespaces():
    from app.services.logintel.collector import KubePodCollector

    collector = KubePodCollector(Settings())
    assert collector._namespaces_excluded("kube-system")
    assert not collector._namespaces_excluded("demo")
    scoped = KubePodCollector(Settings(scan_namespaces="demo"))
    assert scoped._namespaces_excluded("other") and not scoped._namespaces_excluded("demo")


def test_stale_warning_events_on_ready_pod_are_ignored():
    statuses = [{"name": "app", "restart_count": 0, "ready": True, "state": {"running": {}}, "last_state": {}}]
    events = [{"type": "Warning", "reason": "FailedScheduling", "message": "node not ready", "timestamp": NOW}]
    assert diagnose(pod(statuses=statuses, events=events), NOW) is None
