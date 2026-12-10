import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { clusterStatus, listIncidents } from "../api/client";
export function Overview() {
  const cluster = useQuery({ queryKey: ["cluster-status"], queryFn: clusterStatus, refetchInterval: 15000 });
  const incidents = useQuery({ queryKey: ["incidents"], queryFn: listIncidents });
  if (cluster.data && !cluster.data.connected && !incidents.data?.length) {
    return <main><h1>Overview</h1><section className="setup-card"><p className="mode-indicator observe">Observe mode · No cluster connected</p><h2>Connect a Kubernetes cluster to begin</h2><p>Configure a kubeconfig and install Prometheus and Loki. SENTRIQ does not create a fake cluster.</p><Link className="button-link" to="/cluster">Open Connect cluster</Link></section></main>;
  }
  if (incidents.isLoading) return <p>Loading incidents…</p>;
  if (incidents.isError) return <main><h1>Overview</h1><p role="alert">Unable to load incidents. Sign in if authentication is required.</p><Link to="/cluster">Check cluster connection</Link></main>;
  return <main><h1>Live incident feed</h1>{incidents.data?.length ? incidents.data.map(item=><article className="panel incident-card" key={item.id}><span className={`severity ${item.severity}`}>{item.severity}</span>{item.title.startsWith("[DEMO]")&&<span className="demo-badge">DEMO DATA</span>}<h2>{item.title}</h2><p>{item.status}</p><Link to={`/incidents/${item.id}`}>Open incident</Link></article>) : <section className="setup-card"><h2>No incidents yet</h2><p>Connected cluster checks are active. SENTRIQ will show incidents here when evidence indicates an abnormal condition.</p></section>}</main>;
}
