import { useState } from "react";
import { useQuery } from "@tanstack/react-query";

import { adminApi, healthApi, monitoringApi } from "../api/resources";
import ErrorMessage from "../components/ErrorMessage";
import type { MonitoringRange } from "../types";

type Metric = { key: string; label: string; unit?: string };
type Point = { timestamp: number; value: number };

const groups: { title: string; metrics: Metric[] }[] = [
  {
    title: "Application overview",
    metrics: [
      { key: "http_requests", label: "HTTP requests" },
      { key: "http_error_rate", label: "HTTP error rate", unit: "%" },
      { key: "http_latency", label: "Average API latency", unit: "s" },
      { key: "http_server_errors", label: "HTTP server errors" },
      { key: "process_cpu_cores", label: "Backend process CPU", unit: "cores" },
      { key: "process_memory_bytes", label: "Backend process memory", unit: "bytes" },
    ],
  },
  {
    title: "AI generation",
    metrics: [
      { key: "generation_requests", label: "Generation requests" },
      { key: "generation_completed", label: "Completed" },
      { key: "generation_failed", label: "Failed" },
      { key: "generation_needs_review", label: "Needs review" },
      { key: "generation_active", label: "Active" },
      { key: "generation_success_rate", label: "Success rate", unit: "%" },
      { key: "generation_duration", label: "Average duration", unit: "s" },
      { key: "revisions_requested", label: "Revisions requested" },
      { key: "revisions_completed", label: "Revisions completed" },
    ],
  },
  {
    title: "LLM usage",
    metrics: [
      { key: "llm_requests", label: "Instrumented LLM calls" },
      { key: "llm_input_tokens", label: "Input tokens" },
      { key: "llm_output_tokens", label: "Output tokens" },
      { key: "llm_total_tokens", label: "Total tokens" },
      { key: "llm_latency", label: "Average successful call latency", unit: "s" },
      { key: "llm_retries", label: "Retries" },
      { key: "llm_rate_limits", label: "Rate-limit responses" },
      { key: "llm_failures", label: "Instrumented provider failures" },
    ],
  },
  {
    title: "RAG and MCP",
    metrics: [
      { key: "rag_requests", label: "Retrieval requests" },
      { key: "rag_failures", label: "Retrieval failures" },
      { key: "rag_latency", label: "Average retrieval latency", unit: "s" },
      { key: "mcp_pdf_exports", label: "PDF exports" },
      { key: "mcp_docx_exports", label: "DOCX exports" },
      { key: "mcp_failures", label: "MCP failures" },
      { key: "mcp_latency", label: "Average successful export latency", unit: "s" },
    ],
  },
  {
    title: "Reliability and security",
    metrics: [
      { key: "login_success", label: "Successful logins" },
      { key: "login_failure", label: "Rejected logins" },
      { key: "authorization_denied", label: "Instrumented authorization denials" },
      { key: "http_server_errors", label: "HTTP 5xx responses" },
    ],
  },
];

const agents = [
  { key: "agent_profile_analyzer_duration", label: "Profile Analyzer" },
  { key: "agent_ats_optimizer_duration", label: "ATS Optimizer" },
  { key: "agent_resume_writer_duration", label: "Resume Writer" },
  { key: "agent_reviewer_duration", label: "Reviewer" },
];

function valueText(value: number | null | undefined, unit?: string): string {
  if (value == null || !Number.isFinite(value)) return "N/A";
  const formatted = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 }).format(value);
  return unit ? `${formatted} ${unit}` : formatted;
}

function MetricCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-2 break-words text-lg font-semibold text-slate-900">{value}</p>
    </div>
  );
}

function Chart({ title, points }: { title: string; points: Point[] }) {
  if (points.length < 2) {
    return <div className="rounded-lg border border-slate-200 bg-white p-4"><h3 className="font-semibold">{title}</h3><p className="mt-3 text-sm text-slate-500">No data</p></div>;
  }
  const start = points[0].timestamp;
  const duration = Math.max(1, points[points.length - 1].timestamp - start);
  const minimum = Math.min(...points.map((point) => point.value));
  const maximum = Math.max(...points.map((point) => point.value));
  const spread = maximum - minimum || 1;
  const polyline = points.map((point) =>
    `${10 + 480 * (point.timestamp - start) / duration},${110 - 100 * (point.value - minimum) / spread}`,
  ).join(" ");
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4">
      <h3 className="font-semibold">{title}</h3>
      <svg role="img" aria-label={`${title} over selected time range`} viewBox="0 0 500 120" className="mt-3 h-32 w-full">
        <polyline fill="none" stroke="currentColor" strokeWidth="3" className="text-indigo-600" points={polyline} />
      </svg>
      <p className="text-xs text-slate-500">Range: {valueText(minimum)}–{valueText(maximum)}</p>
    </div>
  );
}

function GenerationBreakdown({ metrics }: { metrics: Record<string, number | null> }) {
  const statuses = [
    { key: "generation_completed", label: "Completed" },
    { key: "generation_failed", label: "Failed" },
    { key: "generation_needs_review", label: "Needs review" },
  ];
  const available = statuses.map((item) => metrics[item.key]).filter(
    (value): value is number => value != null && Number.isFinite(value),
  );
  const maximum = Math.max(0, ...available);
  return (
    <div role="img" aria-label="Generation outcome breakdown" className="rounded-lg border border-slate-200 bg-white p-4">
      <h3 className="font-semibold">Generation outcome breakdown</h3>
      {statuses.map((item) => {
        const value = metrics[item.key];
        return <div key={item.key} className="mt-3">
          <div className="flex justify-between text-sm"><span>{item.label}</span><span>{valueText(value)}</span></div>
          {value != null && Number.isFinite(value) && <div className="mt-1 h-2 rounded bg-slate-100"><div className="h-2 rounded bg-indigo-600" style={{ width: `${maximum > 0 ? 100 * value / maximum : 0}%` }} /></div>}
        </div>;
      })}
    </div>
  );
}

function readiness(value: boolean | undefined): string {
  return value === undefined ? "N/A" : value ? "Ready" : "Unavailable";
}

export default function MonitoringPage() {
  const [range, setRange] = useState<MonitoringRange>("1h");
  const [ragMessage, setRagMessage] = useState("");
  const [ragLoading, setRagLoading] = useState(false);
  const monitoring = useQuery({
    queryKey: ["monitoring", range],
    queryFn: () => monitoringApi.get(range),
    refetchInterval: 30_000,
    retry: 1,
  });
  const mcp = useQuery({
    queryKey: ["monitoring-mcp"],
    queryFn: healthApi.mcp,
    refetchInterval: 60_000,
    retry: false,
  });
  const data = monitoring.data;
  const snapshot = data?.prometheus;
  const metrics = snapshot?.metrics ?? {};
  const serviceCards = [
    { label: "Backend scrape", value: metrics.backend_up == null ? "N/A" : metrics.backend_up === 1 ? "Ready" : "Unavailable" },
    { label: "Database", value: readiness(data?.services.database_ready) },
    { label: "LLM provider", value: data ? `${data.services.provider} / ${data.services.model}` : "N/A" },
    { label: "RAG", value: data?.services.rag_enabled === false ? "Disabled" : readiness(data?.services.rag_ready) },
    { label: "MCP", value: mcp.data?.mcp_enabled === false ? "Disabled" : readiness(mcp.isError ? false : typeof mcp.data?.ready === "boolean" ? mcp.data.ready : undefined) },
    { label: "Prometheus", value: snapshot ? snapshot.status : "N/A" },
    { label: "Knowledge source documents", value: valueText(data?.services.rag_ready ? data.services.rag_documents : null) },
    { label: "Indexed chunks", value: valueText(data?.services.rag_ready ? data.services.rag_chunks : null) },
  ];

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Administrator Monitoring</h1>
          <p className="mt-1 text-sm text-slate-500">Operational aggregates only. Values may be cached for 15 seconds.</p>
        </div>
        <div className="flex items-center gap-3">
          <label className="text-sm">Time range
            <select className="ml-2 rounded-lg border border-slate-300 bg-white px-3 py-2" value={range} onChange={(event) => {
              const value = event.target.value;
              if (value === "5m" || value === "1h" || value === "6h" || value === "24h") setRange(value);
            }}>
              <option value="5m">5 minutes</option><option value="1h">1 hour</option>
              <option value="6h">6 hours</option><option value="24h">24 hours</option>
            </select>
          </label>
          <button className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm" onClick={() => { void monitoring.refetch(); void mcp.refetch(); }} disabled={monitoring.isFetching}>Refresh</button>
          <button
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm"
            disabled={ragLoading}
            onClick={async () => {
              setRagLoading(true);
              setRagMessage("");
              try {
                const result = await adminApi.reingestKnowledge();
                setRagMessage(`Re-ingested ${String(result.document_count)} documents and ${String(result.chunk_count)} chunks.`);
                await monitoring.refetch();
              } catch (error) {
                setRagMessage(error instanceof Error ? error.message : "Knowledge re-ingestion failed.");
              } finally {
                setRagLoading(false);
              }
            }}
          >
            {ragLoading ? "Re-ingesting..." : "Re-ingest RAG"}
          </button>
        </div>
      </div>
      {ragMessage && <p role="status" className="text-sm text-slate-600">{ragMessage}</p>}
      {monitoring.isLoading && <p role="status">Loading monitoring data...</p>}
      {monitoring.error && <ErrorMessage message="Monitoring data could not be loaded. Normal application use is unaffected." />}
      {snapshot?.status === "unavailable" && <ErrorMessage message="Prometheus is unavailable. Metrics and alerts cannot be retrieved." />}
      {snapshot?.status === "partial" && <ErrorMessage message="Some Prometheus queries are unavailable. Missing values are shown as N/A." />}
      {data && (
        <>
          <section aria-label="Service health">
            <h2 className="mb-3 text-xl font-bold">Service health</h2>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{serviceCards.map((card) => <MetricCard key={card.label} {...card} />)}</div>
          </section>
          <p className="text-sm text-slate-500">
            Counters and averages reflect instrumented backend process lifetime, not account-wide usage. Charts use the selected time range.
            Process CPU and memory are not whole-machine measurements. Token counts are application-observed, not authoritative provider quotas.
            Observed: {snapshot ? new Date(snapshot.observed_at).toLocaleString() : "N/A"}.
          </p>
          {groups.map((group) => (
            <section key={group.title}>
              <h2 className="mb-3 text-xl font-bold">{group.title}</h2>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {group.metrics.map((metric) => <MetricCard key={metric.key} label={metric.label} value={valueText(metrics[metric.key], metric.unit)} />)}
              </div>
              {group.title === "Application overview" && (
                <div className="mt-3 grid gap-3 lg:grid-cols-2">
                  <Chart title="HTTP requests per second" points={snapshot?.series.http_rate ?? []} />
                  <Chart title="Generation requests per second" points={snapshot?.series.generation_rate ?? []} />
                </div>
              )}
              {group.title === "AI generation" && (
                <div className="mt-3 grid gap-3 lg:grid-cols-2">
                  <GenerationBreakdown metrics={metrics} />
                  {agents.map((agent) => (
                    <div key={agent.key}>
                      <Chart title={`${agent.label} duration (seconds)`} points={snapshot?.series[agent.key] ?? []} />
                      <p className="mt-1 text-xs text-slate-500">Average: {valueText(metrics[agent.key], "s")}</p>
                    </div>
                  ))}
                </div>
              )}
            </section>
          ))}
          <section>
            <h2 className="mb-3 text-xl font-bold">Active alerts</h2>
            {!snapshot?.alerts_available ? <p className="text-sm text-slate-500">Alert information unavailable.</p> :
              snapshot.alerts.length === 0 ? <p className="text-sm text-slate-500">No active alerts.</p> :
                <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
                  <table className="w-full text-left text-sm">
                    <thead><tr><th className="p-3">Alert</th><th className="p-3">Severity</th><th className="p-3">State</th><th className="p-3">Active since</th></tr></thead>
                    <tbody>{snapshot.alerts.map((alert) => <tr key={`${alert.name}-${alert.state}`} className="border-t border-slate-100"><td className="p-3">{alert.name}</td><td className="p-3">{alert.severity}</td><td className="p-3">{alert.state}</td><td className="p-3">{alert.active_at ? new Date(alert.active_at).toLocaleString() : "N/A"}</td></tr>)}</tbody>
                  </table>
                </div>}
            <p className="mt-3 text-xs text-slate-500">Prometheus evaluates alerts. External notifications require optional Alertmanager. Recent application logs are not exposed.</p>
          </section>
        </>
      )}
    </div>
  );
}
