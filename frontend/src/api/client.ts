import type { ClusterStatus, Incident, Role } from "./types";

const API = "/api/v1";
export function token(): string | null { return localStorage.getItem("sentriq_token"); }
export function setToken(value: string): void { localStorage.setItem("sentriq_token", value); }
async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(token() ? { Authorization: `Bearer ${token()}` } : {}), ...init.headers },
  });
  if (!response.ok) throw new Error(`Request failed: ${response.status}`);
  return response.json() as Promise<T>;
}
export const login = (username: string, password: string) => request<{access_token:string;must_change_password:boolean}>("/auth/login", { method:"POST", body: JSON.stringify({username,password}) });
export const changePassword = (current_password: string, new_password: string) =>
  request<{status:string}>("/auth/change-password", { method:"POST", body: JSON.stringify({current_password,new_password}) });
export const me = () => request<{role:Role;must_change_password:boolean}>("/auth/me");
export const clusterStatus = () => request<ClusterStatus>("/cluster/status");
export const listIncidents = () => request<Incident[]>("/incidents");
export const incidentDetail = (id: number) => request<Incident>(`/incidents/${id}`);
