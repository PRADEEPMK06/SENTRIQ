import { useQuery } from "@tanstack/react-query";
import { clusterStatus } from "../api/client";

export function ConnectCluster() {
  const status = useQuery({ queryKey: ["cluster-status"], queryFn: clusterStatus, refetchInterval: 15000 });

  return (
    <main className="cluster-setup">
      <h1>Connect cluster</h1>
      <p>Use a kubeconfig with read-only collection access. SENTRIQ never creates a cluster for you.</p>
      {status.isLoading && <p>Checking the configured Kubernetes context…</p>}
      {status.isError && <p role="alert">Unable to retrieve cluster status. Confirm the backend is available.</p>}
      {status.data && <>
        <p>Active context: <strong className="mono">{status.data.active_context ?? "Not connected"}</strong></p>
        <button type="button" onClick={() => void status.refetch()} disabled={status.isFetching}>
          {status.isFetching ? "Testing…" : "Test connection"}
        </button>
        <p className={status.data.execution_mode === "observe" ? "mode-indicator observe" : "mode-indicator"}>
          {status.data.execution_mode === "observe" ? "Observe mode" : "Execution enabled"}
        </p>
        {!status.data.connected && <div className="setup-help">
          <h2>Get connected</h2>
          <ol>
            <li>Ensure Docker Desktop can reach your cluster API server.</li>
            <li>Run <code>scripts/make-readonly-kubeconfig.ps1</code> on Windows or <code>scripts/make-readonly-kubeconfig.sh</code> on macOS/Linux.</li>
            <li>Set <code>KUBECONFIG_HOST_PATH</code> and, if needed, <code>KUBE_CONTEXT</code> in your environment.</li>
            <li>Install Prometheus and Loki with <code>scripts/install-monitoring.ps1</code> or <code>scripts/install-monitoring.sh</code>.</li>
            <li>Restart Compose, then run this connection test again.</li>
          </ol>
        </div>}
        <section className="cluster-checks" aria-label="Connection checks">
          {status.data.checks.map((check) => <article className={`cluster-check ${check.status}`} key={check.id}>
            <h2><span aria-hidden="true">{check.status === "passed" ? "✓" : "×"}</span> <strong>{check.status === "passed" ? "PASS" : "FAIL"}</strong> · {check.label}</h2>
            <p>{check.message}</p>
            {check.status === "failed" && <p className="fix-hint">Fix: {check.fix_hint}</p>}
          </article>)}
        </section>
        <p>Analyst: {status.data.analyst.message}</p>
      </>}
    </main>
  );
}
