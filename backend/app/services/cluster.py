from __future__ import annotations

import logging
import os
import re
import urllib.parse
from datetime import UTC, datetime
from typing import Any

import httpx
from kubernetes import client
from kubernetes import config as kube_config
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException
from urllib3.exceptions import HTTPError as Urllib3HTTPError

from app.core.config import Settings, settings

logger = logging.getLogger(__name__)
_TLS_ERROR_MARKERS = ("ssl", "tls", "certificate", "hostname mismatch")


def build_service_proxy_url(
    api_server: str,
    namespace: str,
    service: str,
    port: int,
    path: str = "",
) -> str:
    """Build the Kubernetes API service-proxy URL for a monitoring service."""
    for label, value in (("namespace", namespace), ("service", service)):
        if not re.fullmatch(r"[a-z0-9](?:[-a-z0-9.]*[a-z0-9])?", value):
            raise ValueError(f"Invalid Kubernetes {label}: {value!r}")
    if not 1 <= port <= 65535:
        raise ValueError("Service port must be between 1 and 65535")
    suffix = urllib.parse.quote(path.lstrip("/"), safe="/:@-._~")
    base = api_server.rstrip("/")
    proxy = f"{base}/api/v1/namespaces/{namespace}/services/{service}:{port}/proxy"
    return f"{proxy}/{suffix}" if suffix else proxy


def _kubeconfig_path() -> str | None:
    path = os.environ.get("KUBECONFIG", "").strip()
    if path and os.path.isfile(path):
        return path
    return None


def _new_api_client(context: str = "", *, insecure: bool = False) -> client.ApiClient:
    path = _kubeconfig_path()
    if path is None:
        raise ConfigException("No kubeconfig is mounted. Connect a cluster or enable DEMO_MODE.")
    configuration = client.Configuration()
    kube_config.load_kube_config(
        config_file=path,
        context=context or None,
        client_configuration=configuration,
    )
    if insecure:
        configuration.verify_ssl = False
    return client.ApiClient(configuration=configuration)


class KubernetesServiceProxy:
    """Authenticated Kubernetes API proxy access for in-cluster monitoring services."""

    def __init__(
        self,
        service: str,
        namespace: str,
        port: int,
        direct_url: str = "",
        context: str = "",
    ) -> None:
        self.service = service
        self.namespace = namespace
        self.port = port
        self.direct_url = direct_url.strip().rstrip("/")
        self.context = context

    def get(self, path: str, params: dict[str, str] | None = None) -> tuple[int, Any]:
        if self.direct_url:
            response = httpx.get(
                f"{self.direct_url}/{path.lstrip('/')}",
                params=params,
                timeout=5.0,
            )
            response.raise_for_status()
            try:
                return response.status_code, response.json()
            except ValueError:
                return response.status_code, response.text

        api_client = _new_api_client(self.context)
        try:
            proxy_path = build_service_proxy_url(
                api_client.configuration.host,
                self.namespace,
                self.service,
                self.port,
                path,
            )
            try:
                response_data, status_code, _headers = api_client.call_api(
                    proxy_path,
                    "GET",
                    query_params=list((params or {}).items()),
                    response_type="object",
                    _return_http_data_only=False,
                    _request_timeout=5,
                )
                return status_code, response_data
            except (ApiException, Urllib3HTTPError, OSError, ValueError) as exc:
                message = str(exc).lower()
                if not settings.k8s_insecure_skip_tls_verify or not any(
                    marker in message for marker in _TLS_ERROR_MARKERS
                ):
                    raise
                api_client.close()
                api_client = _new_api_client(self.context, insecure=True)
                response_data, status_code, _headers = api_client.call_api(
                    proxy_path,
                    "GET",
                    query_params=list((params or {}).items()),
                    response_type="object",
                    _return_http_data_only=False,
                    _request_timeout=5,
                )
                return status_code, response_data
        finally:
            api_client.close()


def _context_name(context: str) -> str | None:
    if context:
        return context
    path = _kubeconfig_path()
    if path is None:
        return None
    try:
        _contexts, active = kube_config.list_kube_config_contexts(config_file=path)
    except ConfigException as exc:
        logger.warning("Unable to read active Kubernetes context: %s", exc)
        return None
    return active.get("name") if active else None


def _permission_check(api_client: client.ApiClient, namespace: str) -> tuple[bool, str]:
    auth_api = client.AuthorizationV1Api(api_client)
    permissions = (
        ("list", "nodes", "", None),
        ("list", "pods", "", namespace),
        ("list", "events", "", namespace),
        ("get", "pods", "log", namespace),
    )
    denied: list[str] = []
    for verb, resource, subresource, permission_namespace in permissions:
        attributes = client.V1ResourceAttributes(
            namespace=permission_namespace,
            verb=verb,
            resource=resource,
            subresource=subresource or None,
        )
        review = client.V1SelfSubjectAccessReview(
            spec=client.V1SelfSubjectAccessReviewSpec(resource_attributes=attributes)
        )
        result = auth_api.create_self_subject_access_review(review)
        if not result.status or not result.status.allowed:
            denied.append(f"{verb} {resource}{('/' + subresource) if subresource else ''}")
    if denied:
        return False, "Missing " + ", ".join(denied) + f" access for namespace {namespace}."
    return True, f"Can list nodes and read pods, events, and pod logs in namespace {namespace}."


def _resource_values(resources: dict[str, Any] | None) -> dict[str, str]:
    return {
        name: str(value)
        for name, value in (resources or {}).items()
        if name in {"cpu", "memory", "pods"}
    }


def _timestamp_value(value: Any) -> str:
    if value is None:
        return ""
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def get_cluster_overview() -> dict[str, Any]:
    """Return a live snapshot of node health, pod phases, warning events, and metrics."""
    api_client = _new_api_client(settings.kube_context)
    try:
        core = client.CoreV1Api(api_client)
        node_response = core.list_node(_request_timeout=10)
        pod_response = core.list_pod_for_all_namespaces(limit=500, _request_timeout=10)
        event_response = core.list_event_for_all_namespaces(
            field_selector="type=Warning",
            limit=50,
            _request_timeout=10,
        )

        node_metrics: dict[str, dict[str, str]] = {}
        metrics_available = False
        metrics_message = "Metrics API returned no node utilization samples."
        try:
            metrics_response = client.CustomObjectsApi(api_client).list_cluster_custom_object(
                "metrics.k8s.io",
                "v1beta1",
                "nodes",
                _request_timeout=5,
            )
        except ApiException as exc:
            if exc.status not in {403, 404, 503}:
                raise
            metrics_message = f"Metrics API unavailable (HTTP {exc.status})."
        else:
            for item in metrics_response.get("items", []):
                name = item.get("metadata", {}).get("name")
                usage = item.get("usage", {})
                if name:
                    node_metrics[name] = {
                        resource: str(usage[resource])
                        for resource in ("cpu", "memory")
                        if resource in usage
                    }
            metrics_available = bool(node_metrics)
            if metrics_available:
                metrics_message = "Live utilization is provided by the Kubernetes Metrics API."

        nodes = []
        for node in node_response.items:
            metadata = node.metadata
            node_status = node.status
            conditions = getattr(node_status, "conditions", None) or []
            is_ready = any(
                condition.type == "Ready" and condition.status == "True"
                for condition in conditions
            )
            labels = metadata.labels or {}
            roles = sorted(
                label.removeprefix("node-role.kubernetes.io/")
                for label in labels
                if label.startswith("node-role.kubernetes.io/")
            )
            nodes.append(
                {
                    "name": metadata.name,
                    "ready": is_ready,
                    "roles": roles,
                    "capacity": _resource_values(getattr(node_status, "capacity", None)),
                    "allocatable": _resource_values(getattr(node_status, "allocatable", None)),
                    "usage": node_metrics.get(metadata.name),
                }
            )

        pod_phases = {"running": 0, "pending": 0, "failed": 0, "succeeded": 0, "unknown": 0}
        for pod in pod_response.items:
            phase = str(getattr(pod.status, "phase", None) or "unknown").lower()
            pod_phases[phase if phase in pod_phases else "unknown"] += 1

        warning_events = []
        for event in event_response.items:
            involved_object = getattr(event, "involved_object", None)
            timestamp = (
                getattr(event, "last_timestamp", None)
                or getattr(event, "event_time", None)
                or getattr(getattr(event, "metadata", None), "creation_timestamp", None)
            )
            warning_events.append(
                {
                    "timestamp": _timestamp_value(timestamp),
                    "namespace": getattr(event.metadata, "namespace", None) or "",
                    "reason": getattr(event, "reason", None) or "Warning",
                    "message": getattr(event, "message", None) or "",
                    "object_kind": getattr(involved_object, "kind", None) or "",
                    "object_name": getattr(involved_object, "name", None) or "",
                    "count": getattr(event, "count", None) or 1,
                }
            )
        warning_events.sort(key=lambda event: event["timestamp"], reverse=True)

        ready_nodes = sum(node["ready"] for node in nodes)
        total_pods = sum(pod_phases.values())
        return {
            "snapshot_at": datetime.now(UTC).isoformat(),
            "metrics_available": metrics_available,
            "metrics_message": metrics_message,
            "nodes": nodes,
            "pod_summary": {
                "total": total_pods,
                "running": pod_phases["running"],
                "pending": pod_phases["pending"],
                "failed": pod_phases["failed"],
                "succeeded": pod_phases["succeeded"],
                "unknown": pod_phases["unknown"],
            },
            "summary": {
                "node_count": len(nodes),
                "ready_nodes": ready_nodes,
                "warning_events": len(warning_events),
            },
            "recent_warning_events": warning_events[:20],
            "events_truncated": bool(getattr(event_response.metadata, "_continue", "")),
            "pods_truncated": bool(getattr(pod_response.metadata, "_continue", "")),
        }
    finally:
        api_client.close()


def get_live_pod_logs(node: str | None = None, tail_lines: int = 25) -> dict[str, Any]:
    """Read recent container log tails from running pods on one or all nodes."""
    if not 1 <= tail_lines <= 50:
        raise ValueError("tail_lines must be between 1 and 50")

    api_client = _new_api_client(settings.kube_context)
    try:
        core = client.CoreV1Api(api_client)
        response = core.list_pod_for_all_namespaces(limit=500, _request_timeout=10)
        pods = [
            pod
            for pod in response.items
            if pod.status.phase == "Running"
            and getattr(pod.spec, "node_name", None)
            and (node is None or pod.spec.node_name == node)
        ]
        pods.sort(key=lambda pod: (pod.metadata.namespace, pod.metadata.name))
        max_pods = 20
        selected_pods = pods[:max_pods]
        updated_at = datetime.now(UTC).isoformat()
        entries: list[dict[str, str | bool]] = []
        errors: list[dict[str, str]] = []

        for pod in selected_pods:
            for container_status in getattr(pod.status, "container_statuses", None) or []:
                state = getattr(container_status, "state", None)
                last_state = getattr(container_status, "last_state", None)
                previous_modes = []
                if getattr(state, "running", None):
                    previous_modes.append(False)
                if getattr(last_state, "terminated", None):
                    previous_modes.append(True)
                for previous in previous_modes:
                    try:
                        text = core.read_namespaced_pod_log(
                            pod.metadata.name,
                            pod.metadata.namespace,
                            container=container_status.name,
                            tail_lines=tail_lines,
                            since_seconds=300,
                            timestamps=True,
                            limit_bytes=16_384,
                            previous=previous,
                            _request_timeout=10,
                        )
                    except ApiException as exc:
                        if exc.status not in {400, 404}:
                            raise
                        errors.append(
                            {
                                "pod": pod.metadata.name,
                                "container": container_status.name,
                                "message": f"Container log is temporarily unavailable (HTTP {exc.status}).",
                            }
                        )
                        continue

                    for line in (text or "").splitlines():
                        timestamp, separator, message = line.partition(" ")
                        entries.append(
                            {
                                "timestamp": timestamp if separator else updated_at,
                                "node": pod.spec.node_name,
                                "namespace": pod.metadata.namespace,
                                "pod": pod.metadata.name,
                                "container": container_status.name,
                                "previous": previous,
                                "message": message if separator else line,
                            }
                        )

        entries.sort(key=lambda entry: str(entry["timestamp"]), reverse=True)
        max_entries = 500
        return {
            "updated_at": updated_at,
            "node": node,
            "window_seconds": 300,
            "tail_lines_per_container": tail_lines,
            "pods_truncated": len(pods) > max_pods
            or bool(getattr(response.metadata, "_continue", "")),
            "entries_truncated": len(entries) > max_entries,
            "entries": entries[:max_entries],
            "errors": errors,
        }
    finally:
        api_client.close()


def _action_permission_check(api_client: client.ApiClient, namespace: str, action: str) -> None:
    permissions = {
        "restart_pod": ("delete", "pods", None),
        "rollout_restart": ("patch", "deployments", None),
        "scale_deployment": ("patch", "deployments", "scale"),
        "rollback_deployment": ("patch", "deployments", None),
        "patch_resource_limits": ("patch", "deployments", None),
    }
    if action not in permissions:
        raise ValueError(f"Unsupported Kubernetes action: {action}")
    verb, resource, subresource = permissions[action]
    review = client.V1SelfSubjectAccessReview(
        spec=client.V1SelfSubjectAccessReviewSpec(
            resource_attributes=client.V1ResourceAttributes(
                namespace=namespace,
                verb=verb,
                resource=resource,
                subresource=subresource,
            )
        )
    )
    access = client.AuthorizationV1Api(api_client).create_self_subject_access_review(review)
    if not access.status or not access.status.allowed:
        raise PermissionError(f"Kubernetes RBAC denies {verb} {resource} in namespace {namespace}.")


def perform_kubernetes_action(action: str, parameters: dict[str, Any]) -> str:
    """Run one typed, catalogue-approved action after checking the actual RBAC permission."""
    namespace = str(parameters["namespace"])
    api_client = _new_api_client(settings.kube_context)
    try:
        _action_permission_check(api_client, namespace, action)

        apps = client.AppsV1Api(api_client)
        name = str(parameters.get("pod") or parameters.get("deployment") or parameters.get("workload"))
        if action == "restart_pod":
            apps_api = client.CoreV1Api(api_client)
            apps_api.delete_namespaced_pod(name=name, namespace=namespace)
            return f"Deleted pod {name} to trigger its controller restart."
        if action == "rollout_restart":
            restart_time = datetime.now(UTC).isoformat()
            apps.patch_namespaced_deployment(
                name,
                namespace,
                {"spec": {"template": {"metadata": {"annotations": {"kubectl.kubernetes.io/restartedAt": restart_time}}}}},
            )
            return f"Requested a rollout restart for deployment {name}."
        if action == "scale_deployment":
            apps.patch_namespaced_deployment_scale(
                name,
                namespace,
                {"spec": {"replicas": int(parameters["replicas"])}},
            )
            return f"Set deployment {name} replicas to {parameters['replicas']}."
        if action == "rollback_deployment":
            deployment = apps.read_namespaced_deployment(name, namespace)
            current_revision = int(
                (deployment.metadata.annotations or {}).get("deployment.kubernetes.io/revision", "0")
            )
            replica_sets = apps.list_namespaced_replica_set(namespace).items
            owned_sets = [
                replica_set
                for replica_set in replica_sets
                if any(
                    owner.uid == deployment.metadata.uid and owner.kind == "Deployment"
                    for owner in (replica_set.metadata.owner_references or [])
                )
            ]
            requested_revision = parameters.get("revision")
            candidates = [
                replica_set
                for replica_set in owned_sets
                if                 int((replica_set.metadata.annotations or {}).get("deployment.kubernetes.io/revision", "0"))
                < current_revision
                and (
                    requested_revision is None
                    or                     int((replica_set.metadata.annotations or {}).get("deployment.kubernetes.io/revision", "0"))
                    == int(requested_revision)
                )
            ]
            if not candidates:
                raise ValueError(f"No matching previous ReplicaSet exists for deployment {name}.")
            previous = max(
                candidates,
                key=lambda replica_set: int(
                    replica_set.metadata.annotations.get("deployment.kubernetes.io/revision", "0")
                ),
            )
            template = api_client.sanitize_for_serialization(previous.spec.template)
            apps.patch_namespaced_deployment(name, namespace, {"spec": {"template": template}})
            return f"Rolled deployment {name} back to revision {(previous.metadata.annotations or {}).get('deployment.kubernetes.io/revision')}."

        deployment = apps.read_namespaced_deployment(name, namespace)
        containers = deployment.spec.template.spec.containers
        patch_containers = []
        for container in containers:
            limits = dict(container.resources.limits or {}) if container.resources else {}
            limits.update({"cpu": parameters["cpu"], "memory": parameters["memory"]})
            patch_containers.append({"name": container.name, "resources": {"limits": limits}})
        apps.patch_namespaced_deployment(
            name,
            namespace,
            {"spec": {"template": {"spec": {"containers": patch_containers}}}},
        )
        return f"Updated resource limits for deployment {name}."
    finally:
        api_client.close()


def _probe_monitoring(
    api_client: client.ApiClient,
    *,
    name: str,
    namespace: str,
    service: str,
    port: int,
    direct_url: str,
    path: str,
) -> tuple[bool, str]:
    try:
        if direct_url.strip():
            response = httpx.get(f"{direct_url.rstrip('/')}/{path.lstrip('/')}", timeout=5.0)
            response.raise_for_status()
        else:
            proxy_path = build_service_proxy_url(
                api_client.configuration.host,
                namespace,
                service,
                port,
                path,
            )
            api_client.call_api(
                proxy_path,
                "GET",
                response_type="str",
                _return_http_data_only=False,
                _request_timeout=5,
            )
        return True, f"{name} responded successfully."
    except (httpx.HTTPError, ApiException, Urllib3HTTPError, OSError, ValueError) as exc:
        logger.warning("%s connection check failed: %s", name, exc)
        return False, f"{name} could not be reached: {exc}"


def _probe(settings_value: Settings, *, insecure: bool = False) -> dict[str, Any]:
    active_context = _context_name(settings_value.kube_context)
    kube_checks = [
        {
            "id": "kubernetes_api",
            "label": "Kubernetes API reachable",
            "status": "failed",
            "message": "",
            "fix_hint": "Check the selected kubeconfig context and that its API server is reachable from Docker.",
        },
        {
            "id": "permissions",
            "label": "Permissions (pods, events, logs)",
            "status": "failed",
            "message": "",
            "fix_hint": "Run scripts/make-readonly-kubeconfig for read-only collection access.",
        },
    ]
    monitoring_checks = [
        {
            "id": "prometheus",
            "label": "Prometheus reachable",
            "status": "failed",
            "message": "",
            "fix_hint": "Install monitoring with scripts/install-monitoring and check the service namespace/name/port.",
        },
        {
            "id": "loki",
            "label": "Loki reachable",
            "status": "failed",
            "message": "",
            "fix_hint": "Install monitoring with scripts/install-monitoring and check the service namespace/name/port.",
        },
    ]
    try:
        api_client = _new_api_client(settings_value.kube_context, insecure=insecure)
    except ConfigException as exc:
        kube_checks[0]["message"] = str(exc)
        kube_checks[1]["message"] = "Permissions cannot be checked until the Kubernetes API is configured."
        for check in monitoring_checks:
            check["message"] = "Monitoring cannot be checked until the Kubernetes API is configured."
        return {
            "active_context": active_context,
            "checks": kube_checks + monitoring_checks,
            "connected": False,
        }

    try:
        try:
            api_client.call_api(
                "/version",
                "GET",
                response_type="object",
                _return_http_data_only=False,
                _request_timeout=5,
            )
            kube_checks[0].update(status="passed", message="Kubernetes API responded successfully.")
        except (ApiException, Urllib3HTTPError, OSError, ValueError) as exc:
            logger.warning("Kubernetes API check failed: %s", exc)
            kube_checks[0]["message"] = f"Kubernetes API could not be reached: {exc}"
            kube_checks[1]["message"] = "Permissions cannot be checked until the Kubernetes API is reachable."
            for check in monitoring_checks:
                check["message"] = "Monitoring cannot be checked until the Kubernetes API is reachable."
            return {
                "active_context": active_context,
                "checks": kube_checks + monitoring_checks,
                "connected": False,
            }

        try:
            allowed, message = _permission_check(api_client, settings_value.kube_status_namespace)
            kube_checks[1].update(
                status="passed" if allowed else "failed",
                message=message,
            )
        except (ApiException, Urllib3HTTPError, OSError, ValueError) as exc:
            logger.warning("Kubernetes permission check failed: %s", exc)
            kube_checks[1]["message"] = f"Unable to verify Kubernetes permissions: {exc}"

        prom_ok, prom_message = _probe_monitoring(
            api_client,
            name="Prometheus",
            namespace=settings_value.prometheus_namespace,
            service=settings_value.prometheus_service,
            port=settings_value.prometheus_port,
            direct_url=settings_value.prometheus_url,
            path="/-/healthy",
        )
        monitoring_checks[0].update(
            status="passed" if prom_ok else "failed",
            message=prom_message,
        )
        loki_ok, loki_message = _probe_monitoring(
            api_client,
            name="Loki",
            namespace=settings_value.loki_namespace,
            service=settings_value.loki_service,
            port=settings_value.loki_port,
            direct_url=settings_value.loki_url,
            path="/ready",
        )
        monitoring_checks[1].update(
            status="passed" if loki_ok else "failed",
            message=loki_message,
        )
        if insecure:
            for check in kube_checks + monitoring_checks:
                if check["status"] == "passed":
                    check["message"] += " TLS verification is disabled by explicit opt-in."
        return {
            "active_context": active_context,
            "checks": kube_checks + monitoring_checks,
            "connected": all(check["status"] == "passed" for check in kube_checks),
        }
    finally:
        api_client.close()


def get_cluster_status(settings_value: Settings = settings) -> dict[str, Any]:
    """Check Kubernetes, required read permissions, Prometheus, and Loki."""
    status = _probe(settings_value)
    messages = " ".join(check["message"].lower() for check in status["checks"])
    tls_failure = any(marker in messages for marker in _TLS_ERROR_MARKERS)
    if not status["connected"] and tls_failure and settings_value.k8s_insecure_skip_tls_verify:
        logger.warning("Retrying Kubernetes status checks with TLS verification disabled by opt-in")
        status = _probe(settings_value, insecure=True)
    status["execution_mode"] = "enabled" if settings_value.execution_enabled else "observe"
    status["analyst"] = settings_value.analyst_status
    return status
