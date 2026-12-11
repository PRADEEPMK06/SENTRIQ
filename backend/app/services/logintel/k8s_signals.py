"""Deterministic signals derived from Kubernetes pod status and events (plain dicts, offline-testable)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class K8sSignal:
    id: str
    title: str
    severity: str  # low | medium | critical
    cause: str
    action: str
    runbook: str
    weight: float
    container: str = ""
    detail: str = ""


_WAITING = {
    "CrashLoopBackOff": (
        "crashloop", "Container is crash-looping", "critical",
        "The container keeps starting and exiting; the real error is in its previous logs.",
        "Read the previous container logs for the first error; fix config or code, then redeploy.",
        "CrashLoopBackOff", 0.6),
    "ImagePullBackOff": (
        "image_pull", "Image cannot be pulled", "critical",
        "The node cannot pull the container image (wrong tag, missing registry credentials or network).",
        "Verify the image name/tag exists and that imagePullSecrets are set for a private registry.",
        "ImagePullBackOff", 0.95),
    "ErrImagePull": (
        "image_pull", "Image cannot be pulled", "critical",
        "The node cannot pull the container image (wrong tag, missing registry credentials or network).",
        "Verify the image name/tag exists and that imagePullSecrets are set for a private registry.",
        "ImagePullBackOff", 0.95),
    "InvalidImageName": (
        "image_pull", "Invalid image name", "critical",
        "The image reference is malformed.", "Fix the image reference in the manifest.",
        "ImagePullBackOff", 0.95),
    "CreateContainerConfigError": (
        "config_error", "Container configuration error", "critical",
        "A referenced ConfigMap or Secret (or key) does not exist.",
        "Create the missing ConfigMap/Secret or correct the reference in the pod spec.",
        "CrashLoopBackOff", 0.9),
    "CreateContainerError": (
        "config_error", "Container could not be created", "critical",
        "The runtime failed to create the container (bad command, mount or security setting).",
        "Check the container command/args, volume mounts and securityContext.",
        "CrashLoopBackOff", 0.8),
}

_EVENTS = {
    "FailedScheduling": ("unschedulable", "Pod cannot be scheduled", "critical",
        "No node satisfies the pod's resource requests, selectors, taints or volume needs.",
        "Add capacity, lower requests, or fix nodeSelector/tolerations/PVC bindings.",
        "NodePressure", 0.9),
    "FailedMount": ("mount_failed", "Volume mount failed", "critical",
        "A volume, Secret or ConfigMap could not be mounted.",
        "Check the PVC/Secret/ConfigMap exists and the storage backend is healthy.",
        "", 0.85),
    "Unhealthy": ("probe_failing", "Health probe failing", "medium",
        "Readiness or liveness probes are failing.",
        "Check the probe path, port and timing, and whether the app is serving.",
        "CrashLoopBackOff", 0.5),
    "Evicted": ("evicted", "Pod was evicted", "critical",
        "The node evicted the pod under resource pressure.",
        "Check node memory/disk pressure and set realistic requests and limits.",
        "NodePressure", 0.85),
    "FailedCreate": ("create_failed", "Workload controller cannot create pods", "critical",
        "The ReplicaSet/StatefulSet cannot create pods (quota, admission policy or invalid spec).",
        "Check ResourceQuota, LimitRange and admission webhooks.",
        "", 0.75),
    "OOMKilling": ("oom_killed", "Container killed for exceeding memory", "critical",
        "The kernel OOM killer terminated a process.",
        "Raise the memory limit or fix the leak.", "OOMKilled", 0.9),
}


def pod_signals(pod: dict[str, Any], events: list[dict[str, Any]]) -> list[K8sSignal]:
    """Derive signals from container statuses, pod conditions and events."""
    signals: list[K8sSignal] = []
    for status in pod.get("container_statuses", []):
        name = status.get("name", "")
        state = status.get("state") or {}
        last = status.get("last_state") or {}
        waiting = state.get("waiting") or {}
        reason = waiting.get("reason") or ""
        if reason in _WAITING:
            sid, title, sev, cause, action, runbook, weight = _WAITING[reason]
            signals.append(K8sSignal(sid, title, sev, cause, action, runbook, weight, name,
                                     waiting.get("message") or reason))
        terminated = last.get("terminated") or state.get("terminated") or {}
        t_reason = terminated.get("reason") or ""
        exit_code = terminated.get("exit_code")
        if t_reason == "OOMKilled":
            signals.append(K8sSignal(
                "oom_killed", "Container killed for exceeding memory", "critical",
                "The container exceeded its memory limit and was OOMKilled.",
                "Raise the memory limit or fix the leak; compare usage to the configured limit.",
                "OOMKilled", 0.95, name, f"exit code {exit_code}"))
        elif t_reason == "Error" and exit_code not in (0, None) and status.get("restart_count", 0) > 0:
            signals.append(K8sSignal(
                "exit_error", "Container exited with an error", "medium",
                f"The container exited with code {exit_code}.",
                "Read the previous logs to find the failure that caused the exit.",
                "CrashLoopBackOff", 0.4, name, f"exit code {exit_code}"))
        if status.get("restart_count", 0) >= 3 and not reason:
            signals.append(K8sSignal(
                "restarts", "Container restarting repeatedly", "medium",
                "The container has restarted several times.",
                "Inspect previous logs and recent changes.", "CrashLoopBackOff", 0.35, name,
                f"{status['restart_count']} restarts"))
    for condition in pod.get("conditions", []):
        if condition.get("type") == "PodScheduled" and condition.get("status") == "False":
            signals.append(K8sSignal(
                "unschedulable", "Pod cannot be scheduled", "critical",
                condition.get("message") or "The pod is unschedulable.",
                "Add capacity, lower requests, or fix selectors/taints/PVCs.", "NodePressure", 0.9,
                "", condition.get("message") or ""))
    statuses = pod.get("container_statuses", [])
    recovered = (
        pod.get("phase") == "Running" and bool(statuses) and all(st.get("ready") for st in statuses)
    )
    for event in events:
        if event.get("type") == "Normal" or recovered:
            continue  # historical warnings on a pod that is now Ready are not current problems
        spec = _EVENTS.get(event.get("reason", ""))
        if spec:
            sid, title, sev, cause, action, runbook, weight = spec
            signals.append(K8sSignal(sid, title, sev, cause, action, runbook, weight, "",
                                     str(event.get("message", ""))[:300]))
    unique: dict[tuple[str, str], K8sSignal] = {}
    for signal in signals:
        unique.setdefault((signal.id, signal.container), signal)
    return list(unique.values())
