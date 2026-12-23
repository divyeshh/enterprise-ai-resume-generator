import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { healthApi, monitoringApi } from "../api/resources";
import MonitoringPage from "../pages/MonitoringPage";
import type { MonitoringResponse } from "../types";

vi.mock("../api/resources", () => ({
  healthApi: { mcp: vi.fn() },
  monitoringApi: { get: vi.fn() },
}));

const response: MonitoringResponse = {
  services: {
    database_ready: true,
    provider: "mock",
    model: "mock-model",
    rag_enabled: true,
    rag_ready: true,
    rag_documents: 18,
    rag_chunks: 55,
  },
  prometheus: {
    status: "available",
    range: "1h",
    observed_at: "2026-01-01T00:00:00Z",
    metrics: { backend_up: 1, http_requests: 42, llm_input_tokens: null },
    series: { http_rate: [{ timestamp: 1, value: 1 }, { timestamp: 2, value: 2 }] },
    alerts: [{
      name: "ResumeForgeGenerationFailures",
      severity: "warning",
      state: "firing",
      active_at: null,
    }],
    alerts_available: true,
    unavailable_queries: [],
  },
};

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={client}><MonitoringPage /></QueryClientProvider>);
}

beforeEach(() => {
  vi.mocked(monitoringApi.get).mockResolvedValue(response);
  vi.mocked(healthApi.mcp).mockResolvedValue({ ready: true });
});

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

test("shows actual metrics, missing values, charts, and sanitized alerts", async () => {
  renderPage();
  expect(await screen.findByText("mock / mock-model")).toBeInTheDocument();
  expect(screen.getByText("42")).toBeInTheDocument();
  expect(screen.getAllByText("N/A").length).toBeGreaterThan(0);
  expect(screen.getByRole("img", { name: /HTTP requests per second/i })).toBeInTheDocument();
  expect(screen.getByText("ResumeForgeGenerationFailures")).toBeInTheDocument();
  expect(screen.getByText(/application-observed/i)).toBeInTheDocument();
});

test("shows an explicit unavailable state without inventing alerts", async () => {
  vi.mocked(monitoringApi.get).mockResolvedValue({
    ...response,
    prometheus: {
      ...response.prometheus,
      status: "unavailable",
      metrics: {},
      series: {},
      alerts: [],
      alerts_available: false,
    },
  });
  renderPage();
  expect(await screen.findByRole("alert")).toHaveTextContent("Prometheus is unavailable");
  expect(screen.getByText("Alert information unavailable.")).toBeInTheDocument();
});

test("requests a selected time range and supports refresh", async () => {
  const user = userEvent.setup();
  renderPage();
  await screen.findByText("mock / mock-model");
  await user.selectOptions(screen.getByLabelText("Time range"), "6h");
  await waitFor(() => expect(monitoringApi.get).toHaveBeenCalledWith("6h"));
  const calls = vi.mocked(monitoringApi.get).mock.calls.length;
  await user.click(screen.getByRole("button", { name: "Refresh" }));
  await waitFor(() =>
    expect(vi.mocked(monitoringApi.get).mock.calls.length).toBeGreaterThan(calls),
  );
});
