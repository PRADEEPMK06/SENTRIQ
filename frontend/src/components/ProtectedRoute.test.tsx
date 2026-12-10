import { render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { token } from "../api/client";
import { ProtectedRoute } from "./ProtectedRoute";

vi.mock("../api/client", () => ({ token: vi.fn() }));

test("redirects users without a session to sign in", () => {
  vi.mocked(token).mockReturnValue(null);

  render(
    <MemoryRouter initialEntries={["/audit"]}>
      <Routes>
        <Route path="/audit" element={<ProtectedRoute><p>Private audit data</p></ProtectedRoute>} />
        <Route path="/login" element={<p>Sign in to SENTRIQ</p>} />
      </Routes>
    </MemoryRouter>,
  );

  expect(screen.getByText("Sign in to SENTRIQ")).toBeInTheDocument();
  expect(screen.queryByText("Private audit data")).not.toBeInTheDocument();
});

test("renders protected content when a session token exists", () => {
  vi.mocked(token).mockReturnValue("valid-session-token");

  render(
    <MemoryRouter initialEntries={["/audit"]}>
      <Routes>
        <Route path="/audit" element={<ProtectedRoute><p>Private audit data</p></ProtectedRoute>} />
        <Route path="/login" element={<p>Sign in to SENTRIQ</p>} />
      </Routes>
    </MemoryRouter>,
  );

  expect(screen.getByText("Private audit data")).toBeInTheDocument();
});
