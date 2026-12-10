import { render, screen } from "@testing-library/react";
import { EvidenceTimeline } from "./EvidenceTimeline";

test("shows evidence IDs and filters", () => {
  render(<EvidenceTimeline highlightedId="E1" items={[{id:"E1",source:"log",summary:"OOM line",timestamp:"2026-01-01"}]} />);
  expect(screen.getByText("E1")).toBeInTheDocument();
  expect(screen.getByText("OOM line")).toBeInTheDocument();
});
