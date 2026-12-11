# SENTRIQ architecture

SENTRIQ processes signals in a strict pipeline:

1. Collector gathers metrics, logs and Kubernetes events.
2. Detector applies an IsolationForest and hard rules.
3. Correlator creates a typed evidence bundle.
4. Analyst retrieves runbooks and past incidents, but cannot invoke tools.
5. Guardian validates policy and maps hypotheses to allow-listed actions.
6. Human approver approves or rejects.
7. Executor performs only an approved, unexpired remediation.
8. Verifier re-checks anomaly, readiness and error rate before closure.

## Log RCA engine (Phase 10)

`app/services/logintel` implements Collector, Detector and Correlator for pod failures without needing Prometheus or Loki:

1. `collector.py` reads pod status, pod events and the current and previous container logs (read-only RBAC).
2. `parser.py` timestamps and levels each record, folds stack traces, and groups lines into templates.
3. `signatures.py` and `k8s_signals.py` match known failure patterns (OOM, connection refused, DNS, bad credentials, missing config, image pull, crash loops and more).
4. `rca.py` builds time-ordered evidence (E1, E2 ...) with secrets redacted, then ranks hypotheses. Symptoms such as CrashLoopBackOff are folded into the root cause they point to. Every hypothesis cites existing evidence IDs.
5. `orchestrator.py` persists one incident per (namespace, workload, cause) fingerprint, counts repeats, and marks the incident recovered after N quiet scans.

The LLM Analyst remains optional and can only refine what this stage found.

