import { apiRequest, setAccessToken } from "./client";
import type { User } from "../types";

export async function login(email: string, password: string) {
  const result = await apiRequest<{ access_token: string }>(
    "/api/v1/auth/login",
    { method: "POST", body: { email, password } },
  );
  setAccessToken(result.access_token);
  return result;
}

export async function register(fullName: string, email: string, password: string) {
  return apiRequest<User>("/api/v1/auth/register", {
    method: "POST",
    body: { full_name: fullName, email, password },
  });
}

export async function currentUser() {
  return apiRequest<User>("/api/v1/auth/me");
}

export async function registrationPolicy() {
  return apiRequest<Record<string, boolean | string>>(
    "/api/v1/auth/registration-policy",
  );
}

export async function aiAllowance() {
  return apiRequest<{ remaining_operations: number; operation_types: string[] }>(
    "/api/v1/auth/ai-allowance",
  );
}

export function logout() {
  setAccessToken(null);
}
