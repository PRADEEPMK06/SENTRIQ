import type { ClusterLogs, ClusterOverview, ClusterStatus, Incident, Role, ScanResult } from "./types";

const API = "/api/v1";
export function token(): string | null { return localStorage.getItem("sentriq_token"); }
export function setToken(value: string): void { localStorage.setItem("sentriq_token", value); }
export function clearToken(): void { localStorage.removeItem("sentriq_token"); }
export class ApiError extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

function responseErrorMessage(body: string, status: number): string {
  try {
    const payload: unknown = JSON.parse(body);
    if (typeof payload === "object" && payload !== null && "detail" in payload) {
      const detail = payload.detail;
      if (typeof detail === "string" && detail.trim()) return detail;
    }
  } catch {
    return `Request failed with status ${status}`;
  }
  return `Request failed with status ${status}`;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(token() ? { Authorization: `Bearer ${token()}` } : {}), ...init.headers },
  });
  if (!response.ok) {
    throw new ApiError(response.status, responseErrorMessage(await response.text(), response.status));
  }
  return response.json() as Promise<T>;
}
export function apiErrorMessage(error: unknown, fallback: string): string {
  if (!(error instanceof ApiError)) return fallback;
  if (error.status === 401) return "Your sign-in is missing or expired. Sign in to view this data.";
  if (error.status === 403) return `Access denied: ${error.message}`;
  return error.message;
}
export const login = (username: string, password: string) => request<{access_token:string;must_change_password:boolean}>("/auth/login", { method:"POST", body: JSON.stringify({username,password}) });
export const changePassword = (current_password: string, new_password: string) =>
  request<{status:string}>("/auth/change-password", { method:"POST", body: JSON.stringify({current_password,new_password}) });
export const me = () => request<{role:Role;must_change_password:boolean}>("/auth/me");
export const clusterStatus = () => request<ClusterStatus>("/cluster/status");
export const clusterOverview = () => request<ClusterOverview>("/cluster/overview");
export const clusterLogs = (node?: string, tailLines = 25) => {
  const query = new URLSearchParams({ tail_lines: String(tailLines) });
  if (node) query.set("node", node);
  return request<ClusterLogs>(`/cluster/logs?${query.toString()}`);
};
export const listIncidents = () => request<Incident[]>("/incidents");
export const incidentDetail = (id: number) => request<Incident>(`/incidents/${id}`);
export const runScan = () => request<ScanResult>("/scans/run", { method: "POST" });
