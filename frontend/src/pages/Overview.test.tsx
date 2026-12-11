import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { clusterOverview, clusterStatus, listIncidents } from "../api/client";
import { Overview } from "./Overview";

vi.mock("../api/client", () => ({
  clusterOverview: vi.fn(),
  clusterStatus: vi.fn(),
  listIncidents: vi.fn(),
  runScan: vi.fn(),
}));

test("shows live cluster health, warning events, incidents, and metrics availability", async () => {
  vi.mocked(clusterStatus).mockResolvedValue({
    active_context: "minikube",
    connected: true,
    execution_mode: "observe",
    analyst: { status: "not_configured", message: "LLM not configured" },
    checks: [],
  });
  vi.mocked(clusterOverview).mockResolvedValue({
    snapshot_at: "2026-12-10T09:00:00Z",
    metrics_available: false,
    metrics_message: "Metrics API unavailable.",
    nodes: [
      {
        name: "minikube",
        ready: true,
        roles: ["control-plane"],
        capacity: { cpu: "4", memory: "8Gi", pods: "110" },
        allocatable: { cpu: "3900m", memory: "7Gi", pods: "110" },
        usage: null,
      },
    ],
    pod_summary: { total: 3, running: 2, pending: 1, failed: 0, succeeded: 0, unknown: 0 },
    summary: { node_count: 1, ready_nodes: 1, warning_events: 1 },
    recent_warning_events: [
      {
        timestamp: "2026-12-10T09:00:00Z",
        namespace: "watchshop",
        reason: "BackOff",
        message: "Container is restarting",
        object_kind: "Pod",
        object_name: "watchshop-web-0",
        count: 2,
      },
    ],
    events_truncated: false,
    pods_truncated: false,
  });
  vi.mocked(listIncidents).mockResolvedValue([
    { id: 1, title: "OOMKilled", severity: "critical", status: "detected", evidence: [], hypotheses: [] },
  ]);
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });

  render(<MemoryRouter><QueryClientProvider client={queryClient}><Overview /></QueryClientProvider></MemoryRouter>);

  expect(await screen.findByRole("heading", { name: "Cluster overview" })).toBeInTheDocument();
  expect(await screen.findByText("1 / 1")).toBeInTheDocument();
  expect(screen.getByText("2 / 3")).toBeInTheDocument();
  expect(screen.getByText(/Metrics API unavailable\./)).toBeInTheDocument();
  expect(screen.getAllByText("Container is restarting").length).toBeGreaterThan(0);
  expect(screen.getAllByText("OOMKilled").length).toBeGreaterThan(0);
});
