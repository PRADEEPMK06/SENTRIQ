# Changelog

## Phase 1
- Added the FastAPI foundation, SQLAlchemy data model, JWT/RBAC, audit logging, Docker Compose and seed scripts.

## Phase 2
- Added Prometheus, Loki and Kubernetes collectors plus evidence bundle and topology code.

## Phase 3
- Added anomaly features, workload IsolationForest support, hard rules and evaluation scripts.

## Phase 4
- Added OpenAI/Anthropic provider interfaces, RAG, evidence prompts and retrying validation.

## Phase 5
- Added remediation catalogue, policy, approval API, secure executor and verifier.

## Phase 6
- Added the React incident command console and role-aware remediation controls.

## Phase 7
- Added chaos runners, evaluation harness, safety checks and evaluation documentation.

## Phase 8
- Added Helm, Terraform, monitoring scripts, CI and deployment documentation.

## Phase 9
- Moved the Compose entry point to the repository root and added persistent startup secrets, automatic migrations/seeding, health-gated services, and multi-architecture app image publishing.
- Added real kubeconfig-backed cluster checks and Prometheus/Loki API service-proxy access, read-only credential helpers, Observe mode defaults, and cluster setup UI.
- Added generated admin credentials with forced password change and optional labelled demo data.

## Phase 10 (log RCA engine)
- Added the log-intelligence engine (`backend/app/services/logintel`): log parsing with stack-trace folding, JSON log support and template extraction; 15 failure signatures; Kubernetes status/event signals; deterministic evidence-backed root-cause ranking that works without an LLM; secret redaction.
- Added a scan loop that collects pod status, events and current/previous container logs, de-duplicates incidents by fingerprint, and auto-recovers incidents whose signals clear. Added `GET /scans/status` and `POST /scans/run` and a "Scan now" button.
- Evidence now carries real log timestamps instead of the collection time. Incident APIs return summary, occurrence count and evidence excerpts.
- Replaced the invalid Terraform with a validated EKS/ECR/budget configuration, an AWS bootstrap script and a runbook. CORS origins are configurable. Fixed CI (lint, stale frontend tests, Terraform checks).

