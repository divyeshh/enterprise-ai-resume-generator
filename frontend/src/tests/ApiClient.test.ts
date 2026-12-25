import { afterEach, expect, test, vi } from "vitest";

import { apiRequest, setAccessToken } from "../api/client";

afterEach(() => {
  vi.restoreAllMocks();
  setAccessToken(null);
});

test("handles authenticated 204 responses without parsing JSON", async () => {
  const fetchMock = vi.spyOn(window, "fetch").mockResolvedValue(
    new Response(null, { status: 204 }),
  );
  setAccessToken("synthetic-token");
  await expect(apiRequest("/api/v1/jobs/synthetic", { method: "DELETE" }))
    .resolves.toBeUndefined();
  expect(fetchMock).toHaveBeenCalledWith(
    expect.any(String),
    expect.objectContaining({
      method: "DELETE",
      headers: { Authorization: "Bearer synthetic-token" },
    }),
  );
});

test("preserves API errors instead of reporting a network failure", async () => {
  vi.spyOn(window, "fetch").mockResolvedValue(
    new Response(JSON.stringify({ detail: "Job is referenced" }), { status: 409 }),
  );
  await expect(apiRequest("/api/v1/jobs/synthetic", { method: "DELETE" }))
    .rejects.toMatchObject({ status: 409, detail: "Job is referenced" });
});
