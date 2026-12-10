# SENTRIQ

SENTRIQ is a secure, evidence-driven AIOps platform for Kubernetes. It follows Collector -> Detector -> Correlator -> Analyst -> Guardian -> human approval -> Executor -> Verifier.

## Start the platform

With Docker Desktop running, start the platform from this directory:

```shell
docker compose up
```

The command builds the services from this checkout by default, starts PostgreSQL and ChromaDB,
runs database migrations and idempotent seed setup, and serves the console at
http://localhost:5173. The backend API is also available at http://localhost:8000.
No `.env` file is required. On first startup, the backend log prints a generated
administrator password once; sign in as `admin` and change it immediately. Generated
credentials persist in a named Docker volume.

To pull published images instead, set `IMAGE_OWNER` to the GHCR owner and
`IMAGE_PULL_POLICY=always` in `.env`.

To customize settings, copy `.env.example` to `.env`. Add an LLM API key to enable
analysis; without one, the Analyst reports **LLM not configured** while cluster
checks and the rest of the console remain available. To run local Ollama, set
`LLM_PROVIDER=ollama` and `LLM_BASE_URL=http://ollama:11434/v1`, then run
`docker compose --profile ollama up`.

## Connect a real Kubernetes cluster

SENTRIQ does not create or simulate a Kubernetes cluster. Mount an existing
kubeconfig by setting `KUBECONFIG_HOST_PATH` (defaults to `%USERPROFILE%\.kube\config`
on Windows and `~/.kube/config` on macOS/Linux), and optionally set `KUBE_CONTEXT`.
If no context is selected, SENTRIQ starts in disconnected mode; set `KUBE_CONTEXT` or
select one with `kubectl config use-context <context-name>`.
The backend copies the file into a writable container path and rewrites local API
addresses for Docker Desktop. TLS verification stays on; only set
`K8S_INSECURE_SKIP_TLS_VERIFY=true` as an explicit fallback.

For least-privilege collection credentials, run `scripts/make-readonly-kubeconfig.ps1`
on Windows or `scripts/make-readonly-kubeconfig.sh` on macOS/Linux. Install Prometheus
and Loki into the cluster with `scripts/install-monitoring.ps1` or
`scripts/install-monitoring.sh`. Their defaults are `monitoring/prometheus:9090`
and `monitoring/loki:3100`; no port-forward is required. The Connect cluster page
shows the active context and actionable results for the API, read permissions,
Prometheus, and Loki.

## Live overview and audit

Sign in to view the protected cluster snapshot, incidents, and pod logs. Overview
refreshes Kubernetes node, pod, and warning-event data every 15 seconds; Audit
refreshes recent container log tails every 10 seconds. Audit displays Kubernetes
pod/container logs, not host OS or journald logs. CPU and memory usage is shown only
when the cluster's Kubernetes Metrics API supplies real samples; otherwise SENTRIQ
shows node capacity and reports that utilization is unavailable. A connected
Kubernetes API does not imply Prometheus, Loki, or the Metrics API is installed.

Remediation execution is disabled by default. Keep `EXECUTION_ENABLED=false` for
Observe mode; enabling it also requires an explicit namespace allowlist and write
permissions in the connected cluster. `DEMO_MODE=true` adds one clearly marked
sample incident for UI demonstrations without substituting a fake cluster.

## Security

- LLM output is JSON-only and evidence-validated.
- Logs are delimited, redacted and treated as untrusted data.
- Remediation actions are allow-listed and require approver approval.
- Collector and executor use separate Kubernetes identities.
- Audit rows are append-only and never edited through application helpers.

## Troubleshooting

- Docker port conflict: stop the conflicting service or change the Compose host port.
- No context: confirm the host kubeconfig path and selected context in Connect cluster.
- Local cluster access: ensure the cluster API is reachable from Docker Desktop.
- Monitoring check failure: rerun the idempotent install script and confirm service names/ports.
- Admin password: view the backend container logs; the generated initial password is logged once.
- Never commit `.env` or API keys.
