import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { apiErrorMessage, clusterOverview, clusterStatus, listIncidents, runScan } from "../api/client";
import { PodPhaseChart, WarningBreakdown } from "../components/OperationalCharts";
import type { ClusterNode, WarningEvent } from "../api/types";

function formatTime(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function resourceValue(resources: Record<string, string>, name: string): string {
  return resources[name] ?? "—";
}

function NodeRow({ node, metricsAvailable }: { node: ClusterNode; metricsAvailable: boolean }) {
  return (
    <tr>
      <td><strong>{node.name}</strong><small>{node.roles.length ? node.roles.join(", ") : "worker"}</small></td>
      <td><span className={`health-pill ${node.ready ? "healthy" : "unhealthy"}`}>{node.ready ? "Ready" : "Not ready"}</span></td>
      <td>{metricsAvailable && node.usage ? `${resourceValue(node.usage, "cpu")} / ${resourceValue(node.allocatable, "cpu")}` : resourceValue(node.capacity, "cpu")}</td>
      <td>{metricsAvailable && node.usage ? `${resourceValue(node.usage, "memory")} / ${resourceValue(node.allocatable, "memory")}` : resourceValue(node.capacity, "memory")}</td>
      <td>{resourceValue(node.allocatable, "pods")}</td>
    </tr>
  );
}

function WarningRow({ event }: { event: WarningEvent }) {
  return (
    <article className="warning-row">
      <span className="warning-reason">{event.reason}</span>
      <div>
        <strong>{event.object_kind} {event.object_name}</strong>
        <p>{event.message}</p>
        <small>{event.namespace} · {formatTime(event.timestamp)}{event.count > 1 ? ` · repeated ${event.count} times` : ""}</small>
      </div>
    </article>
  );
}

export function Overview() {
  const cluster = useQuery({ queryKey: ["cluster-status"], queryFn: clusterStatus, refetchInterval: 15000 });
  const overview = useQuery({
    queryKey: ["cluster-overview"],
    queryFn: clusterOverview,
    enabled: cluster.data?.connected === true,
    refetchInterval: 15000,
  });
  const incidents = useQuery({ queryKey: ["incidents"], queryFn: listIncidents, refetchInterval: 15000 });
  const queryClient = useQueryClient();
  const scan = useMutation({ mutationFn: runScan, onSuccess: () => queryClient.invalidateQueries({ queryKey: ["incidents"] }) });
  if (cluster.data && !cluster.data.connected && !incidents.data?.length) {
    return (
      <main className="dashboard">
        <header className="page-heading"><p className="eyebrow">OPERATIONS</p><h1>Cluster overview</h1></header>
        <section className="setup-card">
          <span className="setup-icon" aria-hidden="true">!</span>
          <p className="mode-indicator observe">Observe mode · No cluster connected</p>
          <h2>Connect a Kubernetes cluster to begin</h2>
          <p>Configure a kubeconfig and install monitoring services. SENTRIQ does not create a fake cluster.</p>
          <Link className="button-link" to="/cluster">Open connection checks</Link>
        </section>
      </main>
    );
  }
  if (cluster.isError) return <main className="dashboard"><h1>Cluster overview</h1><p role="alert">Unable to retrieve cluster status. Check the backend and cluster connection.</p><Link to="/cluster">Check cluster connection</Link></main>;
  if (cluster.isLoading || (cluster.data?.connected && overview.isLoading)) return <main className="dashboard"><h1>Cluster overview</h1><p>Loading live cluster snapshot…</p></main>;

  const snapshot = overview.data;
  const incidentList = incidents.data ?? [];
  const openIncidents = incidentList.filter((incident) => !["resolved", "closed", "recovered"].includes(incident.status.toLowerCase()));
  const warningEvents = snapshot?.recent_warning_events ?? [];
  const telemetryChecks = cluster.data?.checks.filter((check) => check.id === "prometheus" || check.id === "loki") ?? [];
  const unavailableTelemetry = telemetryChecks.filter((check) => check.status === "failed");

  return (
    <main className="dashboard">
      <header className="dashboard-header">
        <div>
          <p className="eyebrow">LIVE OPERATIONS</p>
          <h1>Cluster overview</h1>
          <p className="muted">{cluster.data?.active_context ?? "Cluster context unavailable"} · Updated {snapshot ? formatTime(snapshot.snapshot_at) : "waiting for snapshot"}</p>
        </div>
        <Link className="button-link" to="/cluster">Connection checks</Link>
      </header>

      {cluster.data?.execution_mode === "observe" && <p className="mode-indicator observe">Observe mode · remediation execution is disabled</p>}
      {overview.isError && <p role="alert" className="dashboard-error">{apiErrorMessage(overview.error, "Unable to load the cluster snapshot. Verify node, pod, event, and log read permissions.")} <Link to="/login">Sign in</Link></p>}

      <section className="metric-cards" aria-label="Cluster summary">
        <article className="metric-card metric-blue"><span>Nodes ready</span><strong>{snapshot ? `${snapshot.summary.ready_nodes} / ${snapshot.summary.node_count}` : "—"}</strong><small>{snapshot?.nodes.some((node) => !node.ready) ? "Attention required" : "Healthy nodes"}</small></article>
        <article className="metric-card metric-teal"><span>Pods running</span><strong>{snapshot ? `${snapshot.pod_summary.running} / ${snapshot.pod_summary.total}` : "—"}</strong><small>{snapshot ? `${snapshot.pod_summary.pending} pending · ${snapshot.pod_summary.failed} failed` : "Snapshot unavailable"}</small></article>
        <article className="metric-card metric-green"><span>Warning events</span><strong>{snapshot?.summary.warning_events ?? "—"}</strong><small>Recent Kubernetes events</small></article>
        <article className="metric-card metric-orange"><span>Open incidents</span><strong>{incidents.isError ? "—" : openIncidents.length}</strong><small>{incidents.isError ? "Incident feed unavailable" : "Awaiting resolution"}</small></article>
      </section>

      {unavailableTelemetry.length > 0 && (
        <aside className="source-alert" aria-label="Telemetry source status">
          <div><strong>Some telemetry sources are unavailable</strong><p>Kubernetes inventory is live, but monitoring integrations need attention.</p></div>
          <div className="source-alert-list">{unavailableTelemetry.map((check) => <span key={check.id}>{check.label.replace(" reachable", "")}: {check.message}</span>)}</div>
          <Link to="/cluster">Review connection checks</Link>
        </aside>
      )}

      {snapshot && <>
        <div className="chart-grid">
          <PodPhaseChart summary={snapshot.pod_summary} />
          <WarningBreakdown events={warningEvents} />
        </div>

        <section className="dashboard-section">
          <div className="section-heading"><div><p className="eyebrow">INFRASTRUCTURE</p><h2>Node inventory</h2></div><Link to="/audit">View node logs</Link></div>
          <div className="table-scroll">
            <table className="data-table">
              <thead><tr><th>Node</th><th>Status</th><th>CPU {snapshot.metrics_available ? "used / allocatable" : "capacity"}</th><th>Memory {snapshot.metrics_available ? "used / allocatable" : "capacity"}</th><th>Pod capacity</th></tr></thead>
              <tbody>{snapshot.nodes.map((node) => <NodeRow key={node.name} node={node} metricsAvailable={snapshot.metrics_available} />)}</tbody>
            </table>
          </div>
          <p className="muted metrics-note">{snapshot.metrics_message}{!snapshot.metrics_available && " Showing node capacity only; usage is not estimated."}</p>
          {snapshot.pods_truncated && <p className="muted">Pod listing was capped by the Kubernetes API response.</p>}
        </section>

        <section className="dashboard-section">
          <div className="section-heading"><div><p className="eyebrow">EVENTS</p><h2>Recent warnings</h2></div><span className="muted">{warningEvents.length} shown</span></div>
          {warningEvents.length ? <div className="warning-list">{warningEvents.map((event, index) => <WarningRow key={`${event.namespace}-${event.object_name}-${event.timestamp}-${index}`} event={event} />)}</div> : <p className="empty-state">No warning events were returned in the current snapshot.</p>}
          {snapshot.events_truncated && <p className="muted">More warning events are available than this snapshot displays.</p>}
        </section>
      </>}

      <section className="dashboard-section">
        <div className="section-heading"><div><p className="eyebrow">SENTRIQ</p><h2>Recent incidents</h2></div><span className="chart-caption">{openIncidents.length} open</span><button type="button" onClick={() => scan.mutate()} disabled={scan.isPending}>{scan.isPending ? "Scanning…" : "Scan now"}</button></div>
        {scan.isError && <p role="alert">{apiErrorMessage(scan.error, "Scan failed.")}</p>}
        {scan.data && <p className="muted">Scanned {scan.data.pods_scanned} pods: {scan.data.created.length} new, {scan.data.updated.length} updated, {scan.data.recovered.length} recovered.{scan.data.error ? ` Collector error: ${scan.data.error}` : ""}</p>}
        {incidents.isError && <p role="alert">{apiErrorMessage(incidents.error, "Unable to load incidents.")} <Link to="/login">Sign in</Link></p>}
        {incidents.isLoading && <p>Loading incidents…</p>}
        {!incidents.isLoading && !incidents.isError && incidentList.length === 0 && <p className="empty-state">No incidents detected. Incident findings will appear here when cluster evidence indicates an abnormal condition.</p>}
        {incidentList.slice(0, 5).map((item) => (
          <article className="incident-row" key={item.id}>
            <span className={`severity ${item.severity}`}>{item.severity}</span>
            {item.title.startsWith("[DEMO]") && <span className="demo-badge">DEMO DATA</span>}
            <div><h3>{item.title}</h3><p className="muted">{item.status}{item.namespace ? ` · ${item.namespace}` : ""}{item.occurrence_count && item.occurrence_count > 1 ? ` · seen ${item.occurrence_count}×` : ""}</p></div>
            <Link to={`/incidents/${item.id}`}>Open incident</Link>
          </article>
        ))}
      </section>
    </main>
  );
}
