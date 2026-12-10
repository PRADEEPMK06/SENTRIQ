import { render, screen } from "@testing-library/react";
import type { PodSummary, WarningEvent } from "../api/types";
import { PodPhaseChart, WarningBreakdown } from "./OperationalCharts";

const podSummary: PodSummary = {
  total: 16,
  running: 14,
  pending: 2,
  failed: 0,
  succeeded: 0,
  unknown: 0,
};

const warningEvents: WarningEvent[] = [
  {
    timestamp: "2026-12-10T09:00:00Z",
    namespace: "ecommerce",
    reason: "Failed",
    message: "ImagePullBackOff",
    object_kind: "Pod",
    object_name: "api-1",
    count: 2,
  },
];

test("plots real pod phases and reports the total", () => {
  render(<PodPhaseChart summary={podSummary} />);

  expect(screen.getByRole("img", { name: /pod phase distribution/i })).toBeInTheDocument();
  expect(screen.getByText("16")).toBeInTheDocument();
  expect(screen.getByText("14")).toBeInTheDocument();
  expect(screen.getByText("2")).toBeInTheDocument();
});

test("shows an explicit empty state instead of fabricated phase data", () => {
  render(<PodPhaseChart summary={{ ...podSummary, total: 0, running: 0, pending: 0 }} />);

  expect(screen.getByText(/no pod phase data is available/i)).toBeInTheDocument();
});

test("groups actual warning events by namespace and occurrence count", () => {
  render(<WarningBreakdown events={warningEvents} />);

  expect(screen.getByText("ecommerce")).toBeInTheDocument();
  expect(screen.getByText("ImagePullBackOff")).toBeInTheDocument();
  expect(screen.getByText("2 occurrences")).toBeInTheDocument();
});
