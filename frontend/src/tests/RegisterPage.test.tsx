import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { register, registrationPolicy } from "../api/auth";
import RegisterPage from "../pages/RegisterPage";

vi.mock("../api/auth", () => ({
  register: vi.fn(),
  registrationPolicy: vi.fn().mockResolvedValue({
    registration_mode: "manual_approval",
    public_registration: true,
  }),
}));

beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(registrationPolicy).mockResolvedValue({
    registration_mode: "manual_approval",
    public_registration: true,
  });
});

afterEach(cleanup);

function renderPage() {
  return render(
    <MemoryRouter>
      <RegisterPage />
    </MemoryRouter>,
  );
}

test("shows field errors instead of silently rejecting invalid registration", async () => {
  const user = userEvent.setup();
  renderPage();
  await user.type(screen.getByLabelText("Full name"), "A");
  await user.type(screen.getByLabelText("Email"), "alex@example.com");
  await user.type(screen.getByLabelText("Password"), "short");
  await user.click(screen.getByRole("button", { name: "Register" }));

  expect(await screen.findByText("Full name is required")).toBeInTheDocument();
  expect(screen.getByText("Use at least 12 characters")).toBeInTheDocument();
  expect(register).not.toHaveBeenCalled();
});

test("explains the backend password complexity requirements", async () => {
  const user = userEvent.setup();
  renderPage();
  await user.type(screen.getByLabelText("Full name"), "Alex Morgan");
  await user.type(screen.getByLabelText("Email"), "alex@example.com");
  await user.type(screen.getByLabelText("Password"), "syntheticpassword");
  await user.click(screen.getByRole("button", { name: "Register" }));

  expect(await screen.findByText(/uppercase.*lowercase.*number.*special/i)).toBeInTheDocument();
  expect(register).not.toHaveBeenCalled();
});

test("shows pending approval after successful registration", async () => {
  const user = userEvent.setup();
  vi.mocked(register).mockResolvedValueOnce({
    id: "synthetic-id",
    full_name: "Alex Morgan",
    email: "alex@example.com",
    role: "user",
    is_active: true,
    is_approved: false,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  });
  renderPage();
  await user.type(screen.getByLabelText("Full name"), "Alex Morgan");
  await user.type(screen.getByLabelText("Email"), "alex@example.com");
  await user.type(screen.getByLabelText("Password"), "SyntheticPass1!");
  await user.click(screen.getByRole("button", { name: "Register" }));

  expect(await screen.findByRole("status")).toHaveTextContent(/administrator must approve/i);
  expect(register).toHaveBeenCalledOnce();
});
