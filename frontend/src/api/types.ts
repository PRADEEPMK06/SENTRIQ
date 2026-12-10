export type Role = "viewer" | "engineer" | "approver";
export interface Evidence { id: string; source: "metric" | "log" | "event"; summary: string; timestamp: string; }
export interface Hypothesis { cause: string; confidence: number; evidence_ids: string[]; reasoning: string; suggested_action: string; }
export interface Incident { id: number; title: string; severity: "low" | "medium" | "critical"; status: string; evidence: Evidence[]; hypotheses: Hypothesis[]; }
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
