export type Role = "viewer" | "engineer" | "approver";
export interface Evidence { id: string; source: "metric" | "log" | "event"; summary: string; timestamp: string; excerpt?: string; }
export interface Hypothesis { cause: string; confidence: number; evidence_ids: string[]; reasoning: string; suggested_action: string; }
export interface Incident {
  id: number;
  title: string;
  severity: "low" | "medium" | "critical";
  status: string;
  evidence: Evidence[];
  hypotheses: Hypothesis[];
  namespace?: string;
  workload?: string;
  summary?: string | null;
  occurrence_count?: number;
  last_seen?: string | null;
}
export interface ScanResult {
  started_at: string;
  finished_at: string | null;
  pods_scanned: number;
  created: number[];
  updated: number[];
  recovered: number[];
  error: string;
}
export interface ClusterCheck {
  id: "kubernetes_api" | "permissions" | "prometheus" | "loki";
  label: string;
  status: "passed" | "failed";
  message: string;
  fix_hint: string;
}
export interface ClusterStatus {
  active_context: string | null;
  connected: boolean;
  execution_mode: "observe" | "enabled";
  analyst: { status: string; message: string };
  checks: ClusterCheck[];
}
export interface ClusterNode {
  name: string;
  ready: boolean;
  roles: string[];
  capacity: Record<string, string>;
  allocatable: Record<string, string>;
  usage: Record<string, string> | null;
}
export interface PodSummary {
  total: number;
  running: number;
  pending: number;
  failed: number;
  succeeded: number;
  unknown: number;
}
export interface WarningEvent {
  timestamp: string;
  namespace: string;
  reason: string;
  message: string;
  object_kind: string;
  object_name: string;
  count: number;
}
export interface ClusterOverview {
  snapshot_at: string;
  metrics_available: boolean;
  metrics_message: string;
  nodes: ClusterNode[];
  pod_summary: PodSummary;
  summary: { node_count: number; ready_nodes: number; warning_events: number };
  recent_warning_events: WarningEvent[];
  events_truncated: boolean;
  pods_truncated: boolean;
}
export interface ClusterLogEntry {
  timestamp: string;
  node: string;
  namespace: string;
  pod: string;
  container: string;
  previous: boolean;
  message: string;
}
export interface ClusterLogs {
  updated_at: string;
  node: string | null;
  window_seconds: number;
  tail_lines_per_container: number;
  pods_truncated: boolean;
  entries_truncated: boolean;
  entries: ClusterLogEntry[];
  errors: { pod: string; container: string; message: string }[];
}
