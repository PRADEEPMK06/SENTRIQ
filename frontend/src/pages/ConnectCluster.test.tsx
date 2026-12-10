import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { clusterStatus } from "../api/client";
import { ConnectCluster } from "./ConnectCluster";

vi.mock("../api/client", () => ({ clusterStatus: vi.fn() }));

test("shows active context, all four checks, and actionable failures", async () => {
  vi.mocked(clusterStatus).mockResolvedValue({
    active_context: "kind-dev",
    connected: false,
    execution_mode: "observe",
    analyst: { status: "not_configured", message: "LLM not configured" },
    checks: [
      { id: "kubernetes_api", label: "Kubernetes API reachable", status: "passed", message: "API is up", fix_hint: "" },
      { id: "permissions", label: "Permissions (pods, events, logs)", status: "failed", message: "No log access", fix_hint: "Create a read-only role" },
      { id: "prometheus", label: "Prometheus reachable", status: "failed", message: "No Prometheus", fix_hint: "Install monitoring" },
      { id: "loki", label: "Loki reachable", status: "passed", message: "Loki is up", fix_hint: "" },
    ],
  });
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });

  render(<QueryClientProvider client={queryClient}><ConnectCluster /></QueryClientProvider>);

  expect(await screen.findByText("kind-dev")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: /PASS.*Kubernetes API reachable/ })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: /FAIL.*Permissions \(pods, events, logs\)/ })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: /FAIL.*Prometheus reachable/ })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: /PASS.*Loki reachable/ })).toBeInTheDocument();
  expect(screen.getByText("Fix: Create a read-only role")).toBeInTheDocument();
  expect(screen.getByText("Observe mode")).toBeInTheDocument();
});

