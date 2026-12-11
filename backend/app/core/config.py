from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "SENTRIQ"
    database_url: str = "postgresql+psycopg://sentriq:sentriq@postgres:5432/sentriq"
    test_database_url: str = "sqlite+aiosqlite:///./sentriq-test.db"
    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    kube_context: str = ""
    k8s_insecure_skip_tls_verify: bool = False
    prometheus_url: str = ""
    prometheus_namespace: str = "monitoring"
    prometheus_service: str = "prometheus"
    prometheus_port: int = 9090
    loki_url: str = ""
    loki_namespace: str = "monitoring"
    loki_service: str = "loki"
    loki_port: int = 3100
    chroma_url: str = "http://chromadb:8000"
    llm_provider: str = "openai"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str = "https://api.openai.com/v1"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    anthropic_api_key: str = ""
    execution_enabled: bool = False
    execution_namespace_allowlist: str = ""
    demo_mode: bool = False
    approval_expiry_minutes: int = 15
    verification_wait_seconds: int = 120
    allowed_namespaces: str = "default,demo"
    admin_password: str = ""
    scan_enabled: bool = True
    scan_interval_seconds: int = 30
    scan_namespaces: str = ""
    scan_exclude_namespaces: str = "kube-system,kube-public,kube-node-lease,sentriq-system"
    scan_max_pods: int = 100
    scan_log_tail_lines: int = 300
    scan_log_max_bytes: int = 65536
    scan_recovery_scans: int = 3
    scan_llm_enrichment: bool = False
    cors_origins: str = "http://localhost:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def execution_namespaces(self) -> set[str]:
        return {name.strip() for name in self.execution_namespace_allowlist.split(",") if name.strip()}

    @property
    def analyst_status(self) -> dict[str, str]:
        provider = self.llm_provider.strip().lower()
        key = self.llm_api_key or self.openai_api_key or self.anthropic_api_key
        if provider in {"ollama", "openai-compatible"}:
            return {"status": "ready", "message": f"LLM provider configured: {provider}"}
        if not key:
            return {"status": "not_configured", "message": "LLM not configured"}
        if provider not in {"openai", "anthropic"}:
            return {"status": "not_configured", "message": f"Unsupported LLM provider: {provider}"}
        return {"status": "ready", "message": f"LLM provider configured: {provider}"}


settings = Settings()
