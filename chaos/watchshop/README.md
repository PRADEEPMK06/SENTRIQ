# Watchshop chaos demo

## Prerequisites

- Docker Desktop, Minikube using the Docker driver, `kubectl`, and Windows PowerShell.
- The local Minikube cluster is running and `kubectl` is using the `minikube` context.
- The original page is at `site\index.html`. SENTRIQ should be connected to this cluster to analyse injections.

## Commands

Run these from `SENTRIQ\chaos\watchshop`:

```powershell
.\scripts\deploy.ps1
.\scripts\status.ps1
.\scripts\break.ps1 -Scenario imagepull
.\scripts\restore.ps1
```

`deploy.ps1` prints a port-forward command for opening the page at `http://127.0.0.1:8081`.
Use `.\scripts\restore.ps1 -Undo` to request a Kubernetes rollout rollback instead of reapplying
the healthy manifests.

## Scenarios

| Scenario | Expected symptom | What SENTRIQ should conclude |
|---|---|---|
| `oomkilled` | Pods restart with `OOMKilled` | The 8Mi memory limit is too low. |
| `crashloop` | Pods enter `CrashLoopBackOff` | The overridden container command exits with an error. |
| `imagepull` | Pods enter `ImagePullBackOff` | The configured image tag cannot be pulled. |
| `http500` | `/` returns HTTP 500 while `/healthz` remains healthy | Nginx is serving an application-level 500 response. |
| `readiness-fail` | Pods remain NotReady and the Service has no endpoints | The readiness probe path is invalid. |
| `scale-zero` | The Deployment has zero replicas and no pods | The workload was scaled to zero. |
