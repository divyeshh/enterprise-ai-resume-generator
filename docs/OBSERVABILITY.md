# ResumeForge AI Observability

## Architecture

The backend exposes a single-process Prometheus registry at `GET /metrics`.
FastAPI middleware records normalized route request counts, duration and active requests.
The generation executor records outcomes, active work and duration. Agent, provider,
RAG and MCP services add bounded safe instrumentation.

Prometheus, Grafana and Alertmanager are monitoring-only Docker services. They bind
to loopback ports only. Grafana credentials must be changed locally and must not be
committed.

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
$env:GRAFANA_ADMIN_PASSWORD = "ChangeMe-Synthetic-Local"
docker compose -f docker-compose.monitoring.yml up -d
```

Start the backend on port 8000 and use loopback Prometheus targets:

```powershell
Set-Location backend
& ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Service URLs:

- Prometheus: http://127.0.0.1:9090
- Alertmanager: http://127.0.0.1:9093
- Grafana: http://127.0.0.1:3000
- Local receiver: http://127.0.0.1:8080

Stop the monitoring stack:

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator
docker compose -f docker-compose.monitoring.yml down
```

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
