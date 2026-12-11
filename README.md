# SENTRIQ

SENTRIQ finds failing pods in a Kubernetes cluster and explains **why** they fail, using the pods'
logs, Kubernetes events and container status. Each problem becomes one incident that names the most
likely root cause, cites the exact log lines and events as numbered evidence (E1, E2, ...), and
suggests a fix and a runbook, so debugging starts from an answer instead of from `kubectl logs`.

Full pipeline: Collector → Detector → Correlator → Analyst → Guardian → human approval → Executor → Verifier.
Detection and root-cause analysis (the first three stages) work **without an LLM key**. The LLM
Analyst and automatic remediation are optional, and remediation is off by default.

## Contents

1. [What you get](#1-what-you-get)
2. [How it works](#2-how-it-works)
3. [Prerequisites](#3-prerequisites)
4. [Quick start (local, about 10 minutes)](#4-quick-start-local-about-10-minutes)
5. [Try it: a demo with real failures](#5-try-it-a-demo-with-real-failures)
6. [Using the console](#6-using-the-console)
7. [Configuration reference](#7-configuration-reference)
8. [Connect your own cluster safely](#8-connect-your-own-cluster-safely)
9. [Optional: Prometheus, Loki and an LLM](#9-optional-prometheus-loki-and-an-llm)
10. [API reference](#10-api-reference)
11. [What SENTRIQ detects](#11-what-sentriq-detects)
12. [Run without Docker (development)](#12-run-without-docker-development)
13. [Tests and quality checks](#13-tests-and-quality-checks)
14. [Deploy to AWS (EKS)](#14-deploy-to-aws-eks)
15. [Security model](#15-security-model)
16. [Troubleshooting](#16-troubleshooting)
17. [Repository layout](#17-repository-layout)
18. [Roadmap](#18-roadmap)

## 1. What you get

- **Automatic scanning:** every 30 seconds (configurable) all pods outside system namespaces are checked.
- **Root-cause analysis from logs:** current and previous (pre-crash) container logs are parsed, stack
  traces are folded into one record, repeated lines are grouped into patterns, and 15 failure
  signatures plus Kubernetes status signals are evaluated.
- **Evidence-backed answers:** every hypothesis lists the evidence IDs it relies on; evidence carries
  the real log timestamps and is secret-redacted before it is stored.
- **One incident per problem:** repeats increase a counter instead of creating duplicates, and an
  incident marks itself *recovered* once its signals disappear for 3 scans.
- **Web console:** overview, incident command view (evidence timeline, ranked hypotheses, remediation
  panel), cluster connection checks, live pod logs, knowledge base, sign-in with roles.
- **Safe by design:** read-only collection, allow-listed remediation, human approval, audit log.

## 2. How it works

```
 Kubernetes API ──► Collector ──► Parser ──► Signatures ──► RCA ranking ──► Incident (Postgres)
 (pods, events,     (read-only)   (levels,     (log + k8s     (evidence       │
  current+previous                 timestamps,  signals)       E1..En,        ▼
  logs)                            templates)                  hypotheses)   Console / API
                                                                             │
                                          optional: LLM Analyst ◄────────────┘
                                          optional: Guardian → approval → Executor → Verifier
```

1. **Collect** (`services/logintel/collector.py`): lists pods and pod events and reads the last 300 log
   lines of every container, plus the *previous* container's logs when it has restarted (that is where
   crash causes live).
2. **Parse** (`parser.py`): extracts timestamp and level (plain text, JSON, `kubectl --timestamps`),
   folds multi-line stack traces, and masks numbers, IPs, UUIDs and paths so thousands of lines
   collapse into a few recurring templates.
3. **Detect** (`signatures.py`, `k8s_signals.py`): matches log signatures (out of memory, connection
   refused, DNS failure, bad credentials, missing config, disk full, ...) and Kubernetes signals
   (CrashLoopBackOff, ImagePullBackOff, OOMKilled, unschedulable, evicted, failed mounts, ...). Warnings
   on a pod that is already Ready are ignored as history.
4. **Rank** (`rca.py`): symptoms such as *CrashLoopBackOff* are folded into the root cause they point to
   (for example *connection refused*). Confidence rises when logs and Kubernetes agree. Output: up to 3
   hypotheses, each with cause, confidence, evidence IDs, reasoning, suggested action and runbook.
5. **Persist** (`orchestrator.py`): one incident per `namespace/workload/cause` fingerprint; every stage
   is written to the append-only audit log.

## 3. Prerequisites

| Tool | Why | Check |
|---|---|---|
| Docker (Docker Desktop, or Docker Engine + Compose v2) | runs the platform | `docker compose version` |
| A Kubernetes cluster you can reach | the thing being monitored | `kubectl get nodes` |
| `kubectl` | demo script, read-only credentials | `kubectl version --client` |
| `kind` (optional) | create a throw-away local cluster | `kind version` |
| `helm` (optional) | install Prometheus/Loki | `helm version` |

SENTRIQ never creates or fakes a cluster. If you have none, create one with kind (next section).

## 4. Quick start (local, about 10 minutes)

### 4.1 Get a cluster

Skip this if `kubectl get nodes` already works against a cluster you want to monitor.

```bash
kind create cluster --name sentriq-demo
kubectl config use-context kind-sentriq-demo
kubectl get nodes          # STATUS must be Ready
```

### 4.2 Get the code and start the platform

```bash
git clone https://github.com/PRADEEPMK06/SENTRIQ.git
cd SENTRIQ
docker compose up --build
```

The first run builds the images, starts PostgreSQL and ChromaDB, applies database migrations and seeds
the database. No `.env` file is required. When ready, the backend log shows:

```
SENTRIQ initial admin password (change it at first login): <generated password>
```

Copy it. It is printed **once** and stored in a Docker volume. If you miss it:
`docker compose logs backend | grep "initial admin password"`.

### 4.3 Sign in

1. Open **http://localhost:5173**.
2. Username `admin`, password from the log. You must then choose a new password.
3. The API is at **http://localhost:8000** (interactive docs: http://localhost:8000/docs).

### 4.4 Make your cluster visible to SENTRIQ

Compose mounts `~/.kube/config` into the backend (read-only) and copies it to a private path inside the
container, rewriting `127.0.0.1`/`localhost` to `host.docker.internal`. Open **Connect cluster**:

- *Kubernetes API* and *Permissions* must be **passed**.
- *Prometheus* and *Loki* may fail. That is fine: scanning does not need them.

If it says "No context selected":

```bash
kubectl config use-context <your-context>
# or choose one explicitly
echo "KUBE_CONTEXT=<your-context>" >> .env && docker compose up -d
```

To use a kubeconfig at another path set `KUBECONFIG_HOST_PATH=/path/to/config` in `.env`.

> **Local clusters (kind, minikube):** their API certificate usually does not list
> `host.docker.internal`, so TLS verification can fail from inside the container. Either run the backend
> natively (section 12), or as a last resort for local clusters only set
> `K8S_INSECURE_SKIP_TLS_VERIFY=true` in `.env`.

### 4.5 Stop and clean up

```bash
docker compose down            # keep data
docker compose down -v         # delete data and the generated passwords too
kind delete cluster --name sentriq-demo
```

## 5. Try it: a demo with real failures

```bash
scripts/demo-failures.sh apply        # honours KUBE_CONTEXT
kubectl -n sentriq-demo get pods      # after ~1 min: orders=Error/CrashLoop, web=ErrImagePull, healthy=Running
```

Wait for the next automatic scan (30 s) or click **Scan now** on the Overview page. Expected incidents
(verified against a real kind cluster):

| Workload | Incident | Why SENTRIQ says so |
|---|---|---|
| `orders` | *Dependency connection refused* (about 80%) | previous-run log `dial tcp 10.96.4.2:5432: connect: connection refused` plus a crash-looping container |
| `web` | *Image cannot be pulled* (about 95%) | container waiting in `ImagePullBackOff`/`ErrImagePull`; suggests checking the tag and `imagePullSecrets` |
| `healthy` | none | no signal |

Open an incident for the summary, ranked hypotheses and the evidence timeline with exact log excerpts.
Now **fix** a problem and watch recovery:

```bash
kubectl -n sentriq-demo set image deploy/web app=nginx:1.27
```

After 3 clean scans (about 90 s) the `web` incident becomes *recovered*. Remove the demo with
`scripts/demo-failures.sh delete`.

More scenarios (OOMKilled, HTTP 5xx, network delay) are in `chaos/scenarios/*.yaml`; `chaos/run.ps1`
is the PowerShell runner and `chaos/watchshop/` is a small sample shop.

## 6. Using the console

| Page | What it shows |
|---|---|
| **Overview** | cluster health, nodes, pod phases, warning events, recent incidents, **Scan now** |
| **Incident** | stage tracker; evidence timeline (filter by metric/log/event, with log excerpts); ranked hypotheses with confidence and clickable evidence chips; remediation panel |
| **Connect cluster** | live checks for the Kubernetes API, permissions, Prometheus, Loki and the LLM |
| **Audit** | recent container log tails (refreshed every 10 s) |
| **Knowledge** | runbooks used as context by the Analyst |

Roles: `viewer` (read), `engineer` (read, run scans), `approver` (approve/reject remediations), `admin`
(everything). The first `admin` is generated at startup.

## 7. Configuration reference

All settings are environment variables (see `.env.example`; copy to `.env` to override).

**Scanner**

| Variable | Default | Meaning |
|---|---|---|
| `SCAN_ENABLED` | `true` | run the background scan loop (needs a mounted kubeconfig) |
| `SCAN_INTERVAL_SECONDS` | `30` | time between scans |
| `SCAN_NAMESPACES` | empty | only scan these namespaces (comma-separated); empty = all except excluded |
| `SCAN_EXCLUDE_NAMESPACES` | `kube-system,kube-public,kube-node-lease,sentriq-system` | never scanned |
| `SCAN_MAX_PODS` | `100` | cap per scan |
| `SCAN_LOG_TAIL_LINES` | `300` | log lines read per container |
| `SCAN_RECOVERY_SCANS` | `3` | clean scans before an incident is marked recovered |

**Platform**

| Variable | Default | Meaning |
|---|---|---|
| `KUBECONFIG_HOST_PATH` | `~/.kube/config` | kubeconfig mounted into the backend |
| `KUBE_CONTEXT` | empty | context to use |
| `K8S_INSECURE_SKIP_TLS_VERIFY` | `false` | disable TLS verification (last resort) |
| `ADMIN_PASSWORD` | generated | initial admin password |
| `JWT_SECRET`, `DATABASE_PASSWORD` | generated, persisted | created on first start |
| `CORS_ORIGINS` | `http://localhost:5173` | browser origins allowed to call the API |
| `DEMO_MODE` | `false` | add one labelled sample incident |
| `EXECUTION_ENABLED` | `false` | allow approved remediations to run |
| `EXECUTION_NAMESPACE_ALLOWLIST` | empty | namespaces where execution is allowed |
| `IMAGE_OWNER`, `IMAGE_PULL_POLICY` | `local`, `build` | set to use published GHCR images instead of building |

**Optional integrations:** `LLM_PROVIDER` (`openai`, `anthropic`, `ollama`, `openai-compatible`),
`LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL`, `PROMETHEUS_*`, `LOKI_*`.

## 8. Connect your own cluster safely

Do not give SENTRIQ an admin kubeconfig. Create a read-only identity (pods, pod logs, events, nodes,
namespaces only):

```bash
KUBE_CONTEXT=<context> scripts/make-readonly-kubeconfig.sh     # writes ~/.kube/sentriq-readonly.kubeconfig
echo "KUBECONFIG_HOST_PATH=$HOME/.kube/sentriq-readonly.kubeconfig" >> .env
docker compose up -d
```

(Windows: `scripts/make-readonly-kubeconfig.ps1`.) Keep `EXECUTION_ENABLED=false`. Enabling execution
also requires an explicit namespace allowlist and a separate write-capable identity.

## 9. Optional: Prometheus, Loki and an LLM

**Metrics and centralised logs** (not needed for scanning):

```bash
scripts/install-monitoring.sh        # Windows: scripts/install-monitoring.ps1
```

Installs kube-prometheus-stack and Loki in namespace `monitoring`; SENTRIQ reaches them through the
Kubernetes API service proxy, with no port-forward. Re-run the **Connect cluster** checks afterwards.

**LLM Analyst** (refines the rule-based findings; it only returns JSON, has no tools, and must cite
evidence IDs or its output is rejected and retried):

```bash
# hosted (set in .env)
LLM_PROVIDER=openai     LLM_API_KEY=sk-...  LLM_MODEL=gpt-4o-mini
LLM_PROVIDER=anthropic  LLM_API_KEY=...     LLM_MODEL=<model id>
# local
LLM_PROVIDER=ollama LLM_BASE_URL=http://ollama:11434/v1 LLM_MODEL=llama3.1
docker compose --profile ollama up
```

Without a key the console shows *LLM not configured*; everything else keeps working.

## 10. API reference

Base URL `http://localhost:8000/api/v1`. Sign in with `POST /auth/login`, then send
`Authorization: Bearer <token>`.

| Method and path | Role | Purpose |
|---|---|---|
| `GET /health` | none | liveness |
| `POST /auth/login`, `GET /auth/me`, `POST /auth/change-password` | none / any | sign-in, password change |
| `GET /cluster/status` | any | connection, permission, Prometheus, Loki, LLM checks |
| `GET /cluster/overview`, `GET /cluster/logs` | any | nodes, pods, warnings, log tails |
| `GET /incidents`, `GET /incidents/{id}` | any | incidents; detail has summary, evidence with excerpts, hypotheses |
| `GET /scans/status` | any | scanner state and last scan result |
| `POST /scans/run` | engineer, approver, admin | scan immediately |
| `POST /remediations/{id}/approve` or `/reject` | approver | decide a proposed action |
| `POST /webhooks/alertmanager` | none | create an incident from an Alertmanager alert |

```bash
TOKEN=$(curl -s localhost:8000/api/v1/auth/login -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"<password>"}' | python3 -c 'import json,sys;print(json.load(sys.stdin)["access_token"])')
curl -s -X POST localhost:8000/api/v1/scans/run -H "Authorization: Bearer $TOKEN"
curl -s localhost:8000/api/v1/incidents -H "Authorization: Bearer $TOKEN"
```

## 11. What SENTRIQ detects

**Log signatures:** out of memory, connection refused, DNS failure, authentication/credential failure,
permission denied, missing file or config, port already in use, TLS/certificate error, disk full, too
many open files, dependency timeouts, upstream 5xx, unhandled exception/panic, database errors, failing
health probes.

**Kubernetes signals:** CrashLoopBackOff, ImagePullBackOff/ErrImagePull, invalid image, config/secret
errors, OOMKilled, repeated restarts, unschedulable pods, failed volume mounts, evictions, probe
failures, controller create failures.

When nothing matches but a pod logs repeated errors, SENTRIQ reports a low-confidence "repeated
application errors" incident with the most common error pattern instead of staying silent. To teach it a
new failure, add an entry to `backend/app/services/logintel/signatures.py`.

## 12. Run without Docker (development)

```bash
# database + vector store only (PostgreSQL is not published to the host by default:
# add a `ports: ["5432:5432"]` entry to the postgres service, or run your own PostgreSQL)
docker compose up -d postgres chromadb

# backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[test]'
export DATABASE_URL=postgresql+psycopg://sentriq:<password>@localhost:5432/sentriq
export KUBECONFIG=$HOME/.kube/config          # the scanner starts when this file exists
python -m alembic upgrade head && python -m app.scripts.seed
uvicorn app.main:app --reload --port 8000

# frontend (separate shell; the dev server proxies /api to localhost:8000)
cd frontend && npm ci && npm run dev          # http://localhost:5173
```

## 13. Tests and quality checks

```bash
cd backend  && ruff check app tests && pytest      # 41 tests, offline (SQLite, mocked Kubernetes)
cd frontend && npm test && npx tsc --noEmit && npm run build
cd deploy/terraform && terraform fmt -check && terraform init -backend=false && terraform validate
```

CI (`.github/workflows/ci.yml`) runs all of these plus image builds and `helm lint`. The evaluation
harness is described in `docs/evaluation/README.md`; report only numbers produced against a real cluster.

## 14. Deploy to AWS (EKS)

Terraform in `deploy/terraform` creates a VPC, EKS, ECR repositories, the EBS CSI driver and a cost
budget. The full runbook (account preparation, state bucket, apply, pushing images, cost, teardown) is in
[`deploy/terraform/README.md`](deploy/terraform/README.md). In short:

```bash
export AWS_PROFILE=sentriq AWS_REGION=ap-south-1
scripts/aws-bootstrap.sh
cd deploy/terraform && cp terraform.tfvars.example terraform.tfvars   # edit it
terraform init -backend-config=backend.hcl && terraform apply
```

Expect roughly USD 150-200/month while running; destroy after demos. The Helm chart for running SENTRIQ
on EKS is not finished yet (see roadmap).

## 15. Security model

- Logs and events are untrusted data: secrets (passwords, tokens, JWTs, AWS keys, connection strings)
  are redacted before storage or any LLM call, and the prompt tells the model to ignore instructions
  found in the data.
- The LLM cannot act; it only returns JSON that must cite real evidence IDs.
- Remediation actions come from an allow-list, need an `approver`, expire, and are refused outside the
  namespace allowlist. Execution is **off** by default.
- Collection uses a read-only identity; execution uses a separate one.
- The audit log is append-only; every stage writes to it.
- JWT authentication with role checks; the initial admin password is generated and must be changed.
- Never commit `.env`, kubeconfigs or API keys (they are gitignored).

See `docs/SECURITY.md`.

## 16. Troubleshooting

| Symptom | Fix |
|---|---|
| Port 5173/8000 already in use | stop the other service or change the host port in `docker-compose.yml` |
| Cannot find admin password | `docker compose logs backend \| grep "initial admin password"` |
| Overview says no cluster connected | `kubectl config use-context ...` or set `KUBE_CONTEXT`; check **Connect cluster** |
| TLS error to the cluster API | use an address reachable from Docker; last resort `K8S_INSECURE_SKIP_TLS_VERIFY=true` |
| No incidents appear | the pod may be in an excluded namespace; click **Scan now** and read the result line (it shows collector errors); `GET /scans/status` |
| `scanner not started` in backend log | no kubeconfig mounted, or `SCAN_ENABLED=false` |
| Permissions check failed | use `scripts/make-readonly-kubeconfig.sh`; the identity needs pods, pods/log, events, nodes, namespaces |
| Incident says "repeated application errors" | no known signature matched; read the evidence excerpt or add a signature |
| Prometheus/Loki checks fail | expected until `scripts/install-monitoring.sh` is run; scanning is unaffected |
| Reset everything | `docker compose down -v` |

## 17. Repository layout

```
backend/app/api/                  REST routers (auth, cluster, incidents, scans, remediations, webhooks)
backend/app/services/logintel/    log parser, signatures, k8s signals, RCA, collector, scan loop
backend/app/services/             analyst, guardian, executor, verifier, detector, correlator, collector
backend/alembic/                  database migrations
backend/tests/                    offline tests
frontend/src/                     React + TypeScript console
deploy/helm/sentriq/              Helm chart (work in progress)
deploy/terraform/                 AWS EKS, ECR, budget
scripts/                          kubeconfig, monitoring, demo, AWS bootstrap
chaos/                            failure scenarios
docs/                             architecture, security, runbooks, evaluation, changelog
```

## 18. Roadmap

- Phase 2: dependency-aware RCA across services, incident grouping, live updates over server-sent events.
- Phase 3: evaluation on a real cluster with labelled failures and published accuracy numbers.
- Phase 4: SSO/OIDC, per-namespace RBAC, self-metrics, production Helm chart on EKS.
