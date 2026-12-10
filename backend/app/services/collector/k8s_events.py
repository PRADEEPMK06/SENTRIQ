from typing import Any

from kubernetes import client
from kubernetes.config import ConfigException, load_incluster_config, load_kube_config


class KubernetesCollector:
    def __init__(self, kube_context: str | None = None) -> None:
        try:
            load_incluster_config()
        except ConfigException:
            load_kube_config(context=kube_context)
        self.core = client.CoreV1Api()

    def collect(self, namespace: str, workload: str) -> list[dict[str, Any]]:
        events = self.core.list_namespaced_event(namespace)
        pods = self.core.list_namespaced_pod(namespace, label_selector=f"app={workload}")
        output: list[dict[str, Any]] = []
        for event in events.items:
            if workload in (event.regarding.name if event.regarding else ""):
                output.append({"source": "event", "reason": event.reason, "message": event.message, "timestamp": event.last_timestamp})
        for pod in pods.items:
            output.append({
                "source": "pod",
                "name": pod.metadata.name,
                "phase": pod.status.phase,
                "container_statuses": [s.to_dict() for s in pod.status.container_statuses or []],
            })
        return output
