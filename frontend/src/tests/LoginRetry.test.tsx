import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, test, vi } from "vitest";

import { login } from "../api/auth";
import LoginPage from "../pages/LoginPage";

const { setSession } = vi.hoisted(() => ({ setSession: vi.fn() }));
vi.mock("../api/auth", () => ({ login: vi.fn() }));
vi.mock("../app/auth-context", () => ({ useAuth: () => ({ setSession }) }));

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

test("allows a login retry after a rejected attempt", async () => {
  vi.mocked(login)
    .mockRejectedValueOnce(new Error("Invalid email or password"))
    .mockResolvedValueOnce({ access_token: "synthetic-token" });
  const user = userEvent.setup();
  render(<MemoryRouter><LoginPage /></MemoryRouter>);
  await user.type(screen.getByLabelText("Email"), "alex@example.com");
  await user.type(screen.getByLabelText("Password"), "synthetic-test-password");
  await user.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password");
  await user.click(screen.getByRole("button", { name: "Sign in" }));
  await waitFor(() => expect(login).toHaveBeenCalledTimes(2));
  expect(setSession).toHaveBeenCalledOnce();
});
