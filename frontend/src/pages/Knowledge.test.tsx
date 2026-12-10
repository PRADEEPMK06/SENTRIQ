import { fireEvent, render, screen } from "@testing-library/react";
import { Knowledge } from "./Knowledge";

test("explains why common Kubernetes errors happen", () => {
  render(<Knowledge />);

  expect(screen.getByRole("heading", { name: "OOMKilled" })).toBeInTheDocument();
  expect(screen.getByText(/memory usage exceeded the container limit/i)).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "ImagePullBackOff" })).toBeInTheDocument();
  expect(screen.getByText(/Kubernetes could not fetch the configured image/i)).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Readiness probe failure" })).toBeInTheDocument();
  expect(screen.getByText(/incorrect probe path or port/i)).toBeInTheDocument();
});

test("searches runbook explanations, not just titles", () => {
  render(<Knowledge />);

  fireEvent.change(screen.getByRole("textbox", { name: "Search runbooks" }), {
    target: { value: "registry authentication" },
  });

  expect(screen.getByRole("heading", { name: "ImagePullBackOff" })).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "OOMKilled" })).not.toBeInTheDocument();
});
