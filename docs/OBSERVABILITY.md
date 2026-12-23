# ResumeForge AI Observability

## Architecture

The backend exposes a single-process Prometheus registry at `GET /metrics`.
FastAPI middleware records normalized route request counts, duration and active requests.
The generation executor records outcomes, active work and duration. Agent, provider,
RAG and MCP services add bounded safe instrumentation.

Prometheus is the only required external monitoring service. It scrapes FastAPI
and stores local history in a named volume. The React administrator monitoring
page obtains predefined aggregated queries and sanitized alert states through
an authenticated administrator-only backend API. The API does not accept
arbitrary queries or upstream URLs, and uses bounded timeouts and caching.
Prometheus evaluates the alert rules independently; external notification
routing, grouping, silencing and delivery require optional Alertmanager.
Grafana and the local alert receiver are optional. Published monitoring ports
bind to loopback; protect the local machine and never commit Grafana credentials.

## Metrics

The main metric families include:

- `resumeforge_http_requests_total`
- `resumeforge_http_request_duration_seconds`
- `resumeforge_http_active_requests`
- `resumeforge_http_error_requests_total`
- `resumeforge_generation_requests_total`
- `resumeforge_generation_active`
- `resumeforge_generation_outcomes_total`
- `resumeforge_generation_duration_seconds`
- `resumeforge_agent_invocations_total`
- `resumeforge_agent_duration_seconds`
- `resumeforge_llm_requests_total`
- `resumeforge_llm_retries_total`
- `resumeforge_llm_rate_limit_events_total`
- `resumeforge_llm_input_tokens_total`
- `resumeforge_llm_output_tokens_total`
- `resumeforge_rag_retrieval_duration_seconds`
- `resumeforge_rag_chunks_retrieved`
- `resumeforge_rag_chunks_included`
- `resumeforge_mcp_exports_total`
- `resumeforge_mcp_export_duration_seconds`
- `resumeforge_auth_events_total`

Labels are bounded and never contain emails, user IDs, resume IDs, prompts or
candidate text.

## Groq provider metrics

Groq provider calls use bounded provider/model labels and expose:

- request count and duration;
- input and output token totals;
- retry count;
- structured-output success/failure.

The provider never exports API keys or prompt content. Groq reasoning tokens
are provider-reported usage when returned and are not synthesized by this app.

## Start monitoring

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator
docker compose -f docker-compose.monitoring.yml up -d --no-build --pull never prometheus
```

Start the backend separately on port 8000 using the desired local provider:

```powershell
Set-Location backend
& ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Service URLs:

- Prometheus: http://127.0.0.1:9090
- Administrator dashboard: http://127.0.0.1:5173/monitoring (administrator login required)

Stop Prometheus without deleting its volume:

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator
docker compose -f docker-compose.monitoring.yml stop prometheus
```

### Optional alert delivery and Grafana

The optional `alerts` profile starts Alertmanager and the local receiver:

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator
docker compose -f docker-compose.monitoring.yml --profile alerts up -d --no-build --pull never
docker compose -f docker-compose.monitoring.yml --profile alerts stop alertmanager receiver
```

For optional Grafana, provide its password interactively in the same PowerShell
session. The password is not echoed; do not commit it. The images must already
be present for the `--pull never` command.

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator
$env:GRAFANA_ADMIN_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Grafana password' -AsSecureString)).Password
docker compose -f docker-compose.monitoring.yml -f docker-compose.monitoring.grafana.yml up -d --no-build --pull never grafana
docker compose -f docker-compose.monitoring.yml -f docker-compose.monitoring.grafana.yml stop grafana
Remove-Item Env:GRAFANA_ADMIN_PASSWORD
```

Optional URLs: Alertmanager http://127.0.0.1:9093, local receiver
http://127.0.0.1:8080, Grafana http://127.0.0.1:3000.

### Limitations

The dashboard displays `N/A` or `No data` when a series is missing or not
finite; some failure and authorization paths are not fully instrumented.
Counters describe the backend process and can reset after restart.
Token totals are application-observed, not account-wide provider usage or
remaining quota. Process CPU and memory are not whole-machine measurements
and may be unavailable on Windows. The dashboard does not expose raw logs,
prompts, candidate data, credentials, or unrestricted PromQL. Prometheus
itself is a separate local service and must not be exposed publicly. The
knowledge document count is the number of discovered source files, not a
verified count of indexed documents; the chunk count comes from the vector store.

## PromQL examples

```promql
sum(rate(resumeforge_http_requests_total[5m]))
sum(rate(resumeforge_http_error_requests_total{status_class="5xx"}[5m]))
resumeforge_generation_active
sum by (outcome) (resumeforge_generation_outcomes_total)
histogram_quantile(0.95, sum by (le, agent) (rate(resumeforge_agent_duration_seconds_bucket[5m])))
sum(resumeforge_llm_output_tokens_total)
sum(resumeforge_mcp_exports_total{outcome="success"})
process_resident_memory_bytes
process_cpu_seconds
```

These are single-process local measurements. They do not include Ollama process
resources or prove distributed availability.

## Alert validation

```powershell
docker run --rm -v "${PWD}/monitoring/prometheus:/prometheus:ro" prom/prometheus:v3.5.0 promtool check rules /prometheus/alerts.yml
docker run --rm -v "${PWD}/monitoring/alertmanager:/alertmanager:ro" prom/alertmanager:v0.28.1 amtool check-config /alertmanager/alertmanager.yml
```

Synthetic firing/resolved receiver payloads:

```powershell
$body = '{"status":"firing","alerts":[{"status":"firing","labels":{"alertname":"SyntheticPhase9Alert"}}]}'
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8080/alerts" -ContentType "application/json" -Body $body

$body = '{"status":"resolved","alerts":[{"status":"resolved","labels":{"alertname":"SyntheticPhase9Alert"}}]}'
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8080/alerts" -ContentType "application/json" -Body $body
```

## Traceability

The existing correlation ID middleware propagates through HTTP and background
generation metadata. Logs include generation ID where appropriate, agent names,
duration and safe error category. Raw prompts, candidate profiles, resume text,
document bytes and credentials are not logged.
