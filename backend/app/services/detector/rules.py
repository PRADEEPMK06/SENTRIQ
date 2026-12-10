from typing import Any


def hard_rule_alerts(pod_status: dict[str, Any], readiness_fail_minutes: int = 5) -> list[str]:
    alerts: list[str] = []
    statuses = pod_status.get("container_statuses", [])
    for status in statuses:
        waiting = status.get("state", {}).get("waiting", {})
        reason = waiting.get("reason", "")
        if reason in {"CrashLoopBackOff", "OOMKilled", "ImagePullBackOff"}:
            alerts.append(reason)
    if int(pod_status.get("readiness_fail_minutes", 0)) > readiness_fail_minutes:
        alerts.append("readiness_failing")
    return list(dict.fromkeys(alerts))
