import asyncio
from dataclasses import dataclass
from datetime import datetime

import httpx

from app.core.config import Settings, settings
from app.services.cluster import KubernetesServiceProxy


@dataclass(frozen=True)
class MetricSeries:
    workload: str
    metric: str
    values: list[tuple[datetime, float]]


class PrometheusCollector:
    """Async, typed range-query interface for workload metrics."""

    def __init__(
        self,
        base_url: str = "",
        client: httpx.AsyncClient | None = None,
        service_proxy: KubernetesServiceProxy | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.client = client
        self.service_proxy = service_proxy

    @classmethod
    def from_settings(cls, config: Settings = settings) -> "PrometheusCollector":
        proxy = KubernetesServiceProxy(
            service=config.prometheus_service,
            namespace=config.prometheus_namespace,
            port=config.prometheus_port,
            direct_url=config.prometheus_url,
            context=config.kube_context,
        )
        return cls(config.prometheus_url, service_proxy=proxy)

    async def range_query(self, query: str, start: datetime, end: datetime, step: str = "30s") -> list[MetricSeries]:
        params = {
            "query": query,
            "start": str(start.timestamp()),
            "end": str(end.timestamp()),
            "step": step,
        }
        if self.service_proxy is not None:
            _status_code, payload = await asyncio.to_thread(
                self.service_proxy.get,
                "/api/v1/query_range",
                params,
            )
        else:
            if not self.base_url:
                raise ValueError("Set a Prometheus URL or construct the collector from Settings.")
            owned = self.client is None
            client = self.client or httpx.AsyncClient(timeout=10)
            try:
                response = await client.get(f"{self.base_url}/api/v1/query_range", params=params)
                response.raise_for_status()
                payload = response.json()
            finally:
                if owned:
                    await client.aclose()
        return [
            MetricSeries(
                workload=result.get("metric", {}).get("workload", "unknown"),
                metric=query,
                values=[(datetime.fromtimestamp(float(ts)), float(value)) for ts, value in result.get("values", []) if value != "NaN"],
            )
            for result in payload.get("data", {}).get("result", [])
        ]

    async def workload_metrics(self, workload: str, start: datetime, end: datetime) -> dict[str, list[MetricSeries]]:
        queries = {
            "cpu": f'sum(rate(container_cpu_usage_seconds_total{{pod=~"{workload}.*"}}[5m]))',
            "memory": f'sum(container_memory_working_set_bytes{{pod=~"{workload}.*"}})',
            "restarts": f'sum(kube_pod_container_status_restarts_total{{pod=~"{workload}.*"}})',
            "latency": f'histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket{{pod=~"{workload}.*"}}[5m])) by (le))',
            "error_rate": f'sum(rate(http_requests_total{{pod=~"{workload}.*",status=~"5.." }}[5m]))',
        }
        return {name: await self.range_query(query, start, end) for name, query in queries.items()}
