from unittest.mock import MagicMock, patch

import pytest

from app.core.config import Settings
from app.services.cluster import build_service_proxy_url, get_cluster_status


def test_service_proxy_url_uses_kubernetes_api_path():
    url = build_service_proxy_url(
        "https://cluster.example:6443",
        "monitoring",
        "prometheus",
        9090,
        "/api/v1/query",
    )

    assert url == (
        "https://cluster.example:6443/api/v1/namespaces/monitoring/"
        "services/prometheus:9090/proxy/api/v1/query"
    )


def test_service_proxy_url_quotes_path_without_changing_query_path():
    url = build_service_proxy_url(
        "https://cluster.example:6443/",
        "monitoring",
        "loki",
        3100,
        "/ready",
    )

    assert url.endswith("/namespaces/monitoring/services/loki:3100/proxy/ready")


def test_service_proxy_url_rejects_invalid_port():
    with pytest.raises(ValueError, match="Service port"):
        build_service_proxy_url("https://cluster.example", "monitoring", "prometheus", 70000)


def test_no_llm_key_is_reported_without_disabling_other_services():
    config = Settings(_env_file=None, llm_provider="openai", llm_api_key="")

    assert config.analyst_status == {"status": "not_configured", "message": "LLM not configured"}
    assert config.execution_enabled is False


def test_missing_kubeconfig_fails_checks_with_setup_guidance(monkeypatch):
    monkeypatch.delenv("KUBECONFIG", raising=False)

    status = get_cluster_status(Settings(_env_file=None))

    assert status["connected"] is False
    assert len(status["checks"]) == 4
    assert "No kubeconfig is mounted" in status["checks"][0]["message"]


def test_cluster_is_connected_when_kubernetes_works_but_monitoring_is_unavailable():
    api_client = MagicMock()
    api_client.configuration.host = "https://cluster.example:6443"
    settings = Settings(_env_file=None)
    with (
        patch("app.services.cluster._new_api_client", return_value=api_client),
        patch("app.services.cluster._context_name", return_value="minikube"),
        patch("app.services.cluster._permission_check", return_value=(True, "Read access works.")),
        patch(
            "app.services.cluster._probe_monitoring",
            side_effect=[
                (False, "Prometheus unavailable."),
                (False, "Loki unavailable."),
            ],
        ),
    ):
        status = get_cluster_status(settings)

    assert status["connected"] is True
    assert [check["status"] for check in status["checks"]] == [
        "passed",
        "passed",
        "failed",
        "failed",
    ]


@pytest.mark.asyncio
async def test_cluster_status_endpoint_is_public_and_returns_four_checks(client):
    payload = {
        "active_context": "work",
        "connected": False,
        "execution_mode": "observe",
        "analyst": {"status": "not_configured", "message": "LLM not configured"},
        "checks": [
            {"id": check, "label": check, "status": "failed", "message": "offline", "fix_hint": "connect"}
            for check in ("kubernetes_api", "permissions", "prometheus", "loki")
        ],
    }
    with patch("app.api.cluster.get_cluster_status", return_value=payload):
        response = await client.get("/api/v1/cluster/status")

    assert response.status_code == 200
    assert [check["id"] for check in response.json()["checks"]] == [
        "kubernetes_api",
        "permissions",
        "prometheus",
        "loki",
    ]
