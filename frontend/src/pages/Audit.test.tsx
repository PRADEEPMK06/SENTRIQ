import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { clusterLogs, clusterOverview } from "../api/client";
import { Audit } from "./Audit";

vi.mock("../api/client", () => ({
  clusterLogs: vi.fn(),
  clusterOverview: vi.fn(),
}));

test("shows real pod logs for the selected node and explains their source", async () => {
  vi.mocked(clusterOverview).mockResolvedValue({
    snapshot_at: "2026-12-10T09:00:00Z",
    metrics_available: false,
    metrics_message: "Metrics API unavailable.",
    nodes: [
      {
        name: "minikube",
        ready: true,
        roles: ["control-plane"],
        capacity: { cpu: "4", memory: "8Gi" },
        allocatable: { cpu: "3900m", memory: "7Gi" },
        usage: null,
      },
    ],
    pod_summary: { total: 1, running: 1, pending: 0, failed: 0, succeeded: 0, unknown: 0 },
    summary: { node_count: 1, ready_nodes: 1, warning_events: 0 },
    recent_warning_events: [],
    events_truncated: false,
    pods_truncated: false,
  });
  vi.mocked(clusterLogs).mockResolvedValue({
    updated_at: "2026-12-10T09:00:00Z",
    node: "minikube",
    window_seconds: 300,
    tail_lines_per_container: 25,
    pods_truncated: false,
    entries_truncated: false,
    entries: [
      {
        timestamp: "2026-12-10T09:00:00Z",
        node: "minikube",
        namespace: "watchshop",
        pod: "watchshop-web-0",
        container: "nginx",
        previous: false,
        message: "watchshop started",
      },
    ],
    errors: [],
  });
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });

  render(<QueryClientProvider client={queryClient}><Audit /></QueryClientProvider>);

  expect(await screen.findByText("watchshop started")).toBeInTheDocument();
  expect(screen.getByText(/container logs from Kubernetes pods/i)).toBeInTheDocument();
  expect(screen.getByText(/not host OS or journald logs/i)).toBeInTheDocument();
  expect(vi.mocked(clusterLogs)).toHaveBeenCalledWith("minikube", 25);
});
