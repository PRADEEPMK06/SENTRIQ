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
