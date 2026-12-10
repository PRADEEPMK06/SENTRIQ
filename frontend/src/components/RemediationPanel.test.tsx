import { render, screen } from "@testing-library/react";
import { RemediationPanel } from "./RemediationPanel";

test("approver-only approve button", () => {
  const viewer=render(<RemediationPanel role="viewer" suggestedAction="restart"/>);
  expect(screen.queryByText("Approve")).not.toBeInTheDocument();
  viewer.unmount();
  render(<RemediationPanel role="approver" suggestedAction="restart"/>);
  expect(screen.getByText("Approve")).toBeInTheDocument();
});
