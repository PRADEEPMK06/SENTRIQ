from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from kubernetes.client.exceptions import ApiException

from app.services.cluster import (
    _permission_check,
    get_cluster_overview,
    get_live_pod_logs,
)


def test_permission_check_covers_cluster_wide_node_and_pod_log_access():
    api_client = MagicMock()
    auth_api = MagicMock()
    auth_api.create_self_subject_access_review.return_value = SimpleNamespace(
        status=SimpleNamespace(allowed=True)
    )

    with patch("app.services.cluster.client.AuthorizationV1Api", return_value=auth_api):
        allowed, _message = _permission_check(api_client)

    assert allowed is True
    attributes = [
        call.args[0].spec.resource_attributes
        for call in auth_api.create_self_subject_access_review.call_args_list
    ]
    assert {attribute.resource for attribute in attributes} == {"nodes", "pods", "events"}
    assert all(attribute.namespace is None for attribute in attributes)


def test_cluster_overview_returns_live_nodes_pods_warnings_and_metrics_status():
    node = SimpleNamespace(
        metadata=SimpleNamespace(
            name="minikube",
            labels={"node-role.kubernetes.io/control-plane": ""},
        ),
        status=SimpleNamespace(
            conditions=[SimpleNamespace(type="Ready", status="True")],
            capacity={"cpu": "4", "memory": "8Gi"},
            allocatable={"cpu": "3900m", "memory": "7Gi"},
        ),
    )
    pod = SimpleNamespace(
        metadata=SimpleNamespace(name="watchshop-web-0", namespace="watchshop"),
        spec=SimpleNamespace(node_name="minikube"),
        status=SimpleNamespace(phase="Running"),
    )
    warning = SimpleNamespace(
        type="Warning",
        reason="BackOff",
        message="Container is restarting",
        last_timestamp=datetime(2026, 12, 10, tzinfo=UTC),
        event_time=None,
        metadata=SimpleNamespace(creation_timestamp=None),
        involved_object=SimpleNamespace(kind="Pod", name="watchshop-web-0"),
        count=2,
    )
    api_client = MagicMock()
    core_api = MagicMock()
    core_api.list_node.return_value = SimpleNamespace(items=[node])
    core_api.list_pod_for_all_namespaces.return_value = SimpleNamespace(
        items=[pod],
        metadata=SimpleNamespace(_continue=""),
    )
    core_api.list_event_for_all_namespaces.return_value = SimpleNamespace(
        items=[warning],
        metadata=SimpleNamespace(_continue=""),
    )
    metrics_api = MagicMock()
    metrics_api.list_cluster_custom_object.side_effect = ApiException(
        status=404,
        reason="Metrics API not found",
    )

    with (
        patch("app.services.cluster._new_api_client", return_value=api_client),
        patch("app.services.cluster.client.CoreV1Api", return_value=core_api),
        patch("app.services.cluster.client.CustomObjectsApi", return_value=metrics_api),
    ):
        overview = get_cluster_overview()

    assert overview["nodes"][0]["name"] == "minikube"
    assert overview["nodes"][0]["ready"] is True
    assert overview["nodes"][0]["capacity"]["memory"] == "8Gi"
    assert overview["pod_summary"]["running"] == 1
    assert overview["pod_summary"]["failed"] == 0
    assert overview["recent_warning_events"][0]["reason"] == "BackOff"
    assert overview["metrics_available"] is False
    assert "Metrics API" in overview["metrics_message"]


def test_live_pod_logs_only_reads_running_pods_from_the_selected_node():
    container_status = SimpleNamespace(
        name="web",
        state=SimpleNamespace(running=SimpleNamespace()),
        last_state=SimpleNamespace(terminated=None),
    )
    matching_pod = SimpleNamespace(
        metadata=SimpleNamespace(name="watchshop-web-0", namespace="watchshop"),
        spec=SimpleNamespace(node_name="minikube"),
        status=SimpleNamespace(phase="Running", container_statuses=[container_status]),
    )
    other_node_pod = SimpleNamespace(
        metadata=SimpleNamespace(name="other-0", namespace="default"),
        spec=SimpleNamespace(node_name="worker"),
        status=SimpleNamespace(phase="Running", container_statuses=[container_status]),
    )
    api_client = MagicMock()
    core_api = MagicMock()
    core_api.list_pod_for_all_namespaces.return_value = SimpleNamespace(
        items=[matching_pod, other_node_pod],
        metadata=SimpleNamespace(_continue=""),
    )
    core_api.read_namespaced_pod_log.return_value = (
        "2026-12-10T09:00:00Z upstream request timed out"
    )

    with (
        patch("app.services.cluster._new_api_client", return_value=api_client),
        patch("app.services.cluster.client.CoreV1Api", return_value=core_api),
    ):
        logs = get_live_pod_logs(node="minikube", tail_lines=20)

    assert len(logs["entries"]) == 1
    assert logs["entries"][0]["node"] == "minikube"
    assert logs["entries"][0]["pod"] == "watchshop-web-0"
    assert logs["entries"][0]["message"] == "upstream request timed out"
    core_api.read_namespaced_pod_log.assert_called_once()
