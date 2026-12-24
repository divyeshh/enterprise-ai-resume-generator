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
vi.mock("../api/resources", () => ({
  adminApi: {
    listUsers: vi.fn(),
    setApproval: vi.fn(),
    setActivation: vi.fn(),
    overview: vi.fn(),
  },
}));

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

test("regular users have My Profile navigation without system health", () => {
  renderNavigation("user");
  expect(screen.getByRole("link", { name: "My Profile" })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "System Health" })).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Monitoring" })).not.toBeInTheDocument();
});

test("administrators have operational navigation without personal resume links", () => {
  renderNavigation("admin");
  expect(screen.getByRole("link", { name: "System Health" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Monitoring" })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "My Profile" })).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Create Resume" })).not.toBeInTheDocument();
});

test("administrator dashboard shows user statistics rather than resume counts", async () => {
  vi.mocked(adminApi.listUsers).mockResolvedValue([user, { ...user, id: "pending", is_approved: false }]);
  vi.mocked(adminApi.overview).mockResolvedValue({
    total_users: 2,
    approved_users: 1,
    pending_users: 1,
    inactive_users: 0,
    total_resumes: 3,
    completed_generations: 1,
    failed_generations: 1,
    needs_review_generations: 1,
    active_generations: 0,
  });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><MemoryRouter><AdminDashboard /></MemoryRouter></QueryClientProvider>);
  expect(await screen.findByText("Pending approval")).toBeInTheDocument();
  expect(screen.getByText("Generated resumes")).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Manage users" })).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Generation activity" })).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Audit logs" })).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "View monitoring" })).not.toBeInTheDocument();
});
