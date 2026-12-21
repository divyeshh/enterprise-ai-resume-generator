# ResumeForge AI Deployment

## Prerequisites

- Windows 11 or 10 with Docker Desktop.
- Python 3.12 for host validation.
- Node.js 24.2.0 and npm 11.3.0 for frontend development.
- Ollama using qwen2.5:7b on the Windows host.
- PostgreSQL runs only inside Docker Compose.

## Required secrets

Set values in the current PowerShell session or an ignored local `.env` file:

```powershell
$env:POSTGRES_PASSWORD = "Generate-A-Strong-Synthetic-Password"
$env:JWT_SECRET = "Generate-A-Synthetic-JWT-Secret-At-Least-32-Characters"
$env:GRAFANA_ADMIN_PASSWORD = "Generate-A-Synthetic-Grafana-Password"
```

Never commit these values.

## Build and start

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator
docker compose config --quiet
docker compose build backend frontend
docker compose up -d postgres migrate
docker compose ps
docker compose up -d backend frontend
```

The migrate service exits successfully after Alembic completes. The backend waits
for PostgreSQL and for migration completion.

Application URLs:

- Frontend: http://127.0.0.1
- Backend: http://127.0.0.1:8000
- Metrics: http://127.0.0.1:8000/metrics

## Administrator initialization

```powershell
docker compose exec -T `
  -e ADMIN_FULL_NAME="Synthetic Docker Administrator" `
  -e ADMIN_EMAIL="docker.admin@example.com" `
  -e ADMIN_PASSWORD="SyntheticDockerAdmin123!" `
  backend python -m scripts.init_admin
```

## Ollama host connectivity

```powershell
docker compose exec -T backend python -c "import urllib.request; print(urllib.request.urlopen('http://host.docker.internal:11434/api/tags', timeout=5).status)"
```

Do not expose Ollama publicly. Windows Ollama listening configuration must remain
limited to the host/Docker Desktop use case.

## Persistence

```text
postgres_data: PostgreSQL database
chroma_data: ChromaDB vector data
huggingface_cache: local embedding model cache
```

Ordinary `docker compose down` preserves named volumes. Do not use `down -v`
unless intentionally deleting all persisted application data.

## Monitoring profile

```powershell
docker compose -f docker-compose.monitoring.yml up -d
```

Monitor Grafana with a local-only credential. The monitoring stack uses loopback
ports and the main Compose stack does not expose PostgreSQL publicly.

## Stop

```powershell
docker compose -f docker-compose.monitoring.yml down
docker compose down
```
