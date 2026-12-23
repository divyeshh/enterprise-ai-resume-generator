import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, test, vi } from "vitest";

import { useAuth } from "../app/auth-context";
import { adminApi } from "../api/resources";
import AppLayout from "../layout/AppLayout";
import { AdminDashboard } from "../pages/AdminPage";
import type { User } from "../types";

vi.mock("../app/auth-context", () => ({ useAuth: vi.fn() }));
vi.mock("../api/resources", () => ({ adminApi: { listUsers: vi.fn(), setApproval: vi.fn() } }));

const user: User = {
  id: "synthetic-user", full_name: "Synthetic User", email: "synthetic@example.com",
  role: "user", is_active: true, is_approved: true, created_at: "", updated_at: "",
};

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

function renderNavigation(role: User["role"]) {
  vi.mocked(useAuth).mockReturnValue({
    user: { ...user, role }, loading: false, logout: vi.fn(), setSession: vi.fn(),
  });
  render(<MemoryRouter><AppLayout /></MemoryRouter>);
}

test("regular users have resume navigation without system health", () => {
  renderNavigation("user");
  expect(screen.getByRole("link", { name: "Candidate Profiles" })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "System Health" })).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Monitoring" })).not.toBeInTheDocument();
});

test("administrators have operational navigation without personal resume links", () => {
  renderNavigation("admin");
  expect(screen.getByRole("link", { name: "System Health" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Monitoring" })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Candidate Profiles" })).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Generate Resume" })).not.toBeInTheDocument();
});

test("administrator dashboard shows user statistics rather than resume counts", async () => {
  vi.mocked(adminApi.listUsers).mockResolvedValue([user, { ...user, id: "pending", is_approved: false }]);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><MemoryRouter><AdminDashboard /></MemoryRouter></QueryClientProvider>);
  expect(await screen.findByText("Awaiting approval")).toBeInTheDocument();
  expect(screen.getByText("Active users")).toBeInTheDocument();
  expect(screen.queryByText("Resumes")).not.toBeInTheDocument();
});
