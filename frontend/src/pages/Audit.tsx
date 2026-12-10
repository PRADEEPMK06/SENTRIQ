import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { apiErrorMessage, clusterLogs, clusterOverview } from "../api/client";

function formatTime(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

export function Audit() {
  const [selectedNode, setSelectedNode] = useState("");
  const overview = useQuery({
    queryKey: ["cluster-overview"],
    queryFn: clusterOverview,
    refetchInterval: 15000,
  });
  const node = selectedNode === "*" ? undefined : selectedNode || overview.data?.nodes[0]?.name;
  const logs = useQuery({
    queryKey: ["cluster-logs", node],
    queryFn: () => clusterLogs(node, 25),
    enabled: overview.isSuccess,
    refetchInterval: 10000,
  });

  return (
    <main className="audit-page">
      <header className="dashboard-header">
        <div><p className="eyebrow">LIVE OPERATIONS</p><h1>Node logs</h1>
          <p className="muted">Recent container output collected from Kubernetes pods.</p>
        </div>
        <label className="node-filter">Node
          <select aria-label="Filter logs by node" value={selectedNode || node || "*"} onChange={(event) => setSelectedNode(event.target.value)}>
            <option value="*">All nodes</option>
            {overview.data?.nodes.map((item) => <option value={item.name} key={item.name}>{item.name}</option>)}
          </select>
        </label>
      </header>

      <aside className="log-source-note">
        <strong>Log source</strong>
        <p>These are container logs from Kubernetes pods, refreshed every 10 seconds. They are not host OS or journald logs.</p>
      </aside>

      {overview.isLoading && <p>Loading nodes…</p>}
      {overview.isError && <p role="alert">{apiErrorMessage(overview.error, "Unable to retrieve nodes. Check cluster connectivity and pod read permissions.")} <Link to="/login">Sign in</Link></p>}
      {logs.isLoading && <p>Loading recent container logs…</p>}
      {logs.isError && <p role="alert">{apiErrorMessage(logs.error, "Unable to retrieve pod logs. Check pod/log read permission in the kubeconfig.")} <Link to="/login">Sign in</Link></p>}
      {logs.data && <>
        <div className="log-toolbar">
          <span>{node ? `Node: ${node}` : "All nodes"} · last 5 minutes · up to {logs.data.tail_lines_per_container} lines per container</span>
          <span role="status">{logs.isFetching ? "Refreshing…" : `Updated ${formatTime(logs.data.updated_at)}`}</span>
        </div>
        {logs.data.entries.length ? <div className="log-stream" aria-label="Recent pod container logs">
          {logs.data.entries.map((entry, index) => (
            <article className="log-entry" key={`${entry.timestamp}-${entry.namespace}-${entry.pod}-${entry.container}-${index}`}>
              <time>{formatTime(entry.timestamp)}</time>
              <span className="log-location">{entry.namespace}/{entry.pod} · {entry.container}{entry.previous ? " · previous" : ""}</span>
              <pre>{entry.message}</pre>
            </article>
          ))}
        </div> : <p className="empty-state">No recent container log lines were returned for this node.</p>}
        {logs.data.errors.map((error, index) => <p role="status" className="muted" key={`${error.pod}-${error.container}-${index}`}>{error.pod}/{error.container}: {error.message}</p>)}
        {(logs.data.pods_truncated || logs.data.entries_truncated) && <p className="muted">The API response was limited; not all pods or log lines are shown.</p>}
      </>}
    </main>
  );
}
