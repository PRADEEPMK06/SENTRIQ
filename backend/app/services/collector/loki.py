import asyncio
import re

import httpx

from app.core.config import Settings, settings
from app.services.cluster import KubernetesServiceProxy

_SECRETS = re.compile(r"(?i)(authorization|bearer|token|password|api[_-]?key)\s*[:=]\s*[^\s,]+")


def redact(text: str) -> str:
    return _SECRETS.sub("[REDACTED]", text)


class LokiCollector:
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
    def from_settings(cls, config: Settings = settings) -> "LokiCollector":
        proxy = KubernetesServiceProxy(
            service=config.loki_service,
            namespace=config.loki_namespace,
            port=config.loki_port,
            direct_url=config.loki_url,
            context=config.kube_context,
        )
        return cls(config.loki_url, service_proxy=proxy)

    async def query(self, namespace: str, pods: list[str], start_ns: int, end_ns: int) -> list[str]:
        pod_regex = "|".join(re.escape(pod) for pod in pods)
        logql = f'{{namespace="{namespace}", pod=~"{pod_regex}"}}'
        params = {"query": logql, "start": str(start_ns), "end": str(end_ns), "limit": "100"}
        if self.service_proxy is not None:
            _status_code, payload = await asyncio.to_thread(
                self.service_proxy.get,
                "/loki/api/v1/query_range",
                params,
            )
        else:
            if not self.base_url:
                raise ValueError("Set a Loki URL or construct the collector from Settings.")
            owned = self.client is None
            client = self.client or httpx.AsyncClient(timeout=10)
            try:
                response = await client.get(
                    f"{self.base_url}/loki/api/v1/query_range",
                    params=params,
                )
                response.raise_for_status()
                payload = response.json()
            finally:
                if owned:
                    await client.aclose()
        return [
            redact(entry[1])
            for stream in payload.get("data", {}).get("result", [])
            for entry in stream.get("values", [])
        ]
