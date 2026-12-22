# ResumeForge AI Demonstration Guide

## Prerequisites

- Windows with Docker Desktop.
- Python 3.12.
- Node.js 24.2.0 and npm 11.3.0.
- Groq key only for real cloud generation.
- Mock provider and synthetic data for repeatable browser acceptance.

## Mock acceptance setup

The Playwright acceptance test requires a dedicated mock-LLM backend:

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator
$env:DATABASE_URL = "sqlite:///C:/Users/chdiv/Desktop/LLMaxis/enterprise-ai-resume-generator/.phase11-browser.db"
$env:JWT_SECRET = "Synthetic-Browser-JWT-Secret"
$env:LLM_PROVIDER = "mock"
$env:RAG_ENABLED = "false"
Set-Location backend
& ..\.venv\Scripts\python.exe -m alembic upgrade head
& ..\.venv\Scripts\python.exe -m scripts.init_admin
& ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Use synthetic administrator credentials only.

## Frontend

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator\frontend
npm run dev
```

Open http://127.0.0.1:5173.

## Five-minute walkthrough

1. Register or sign in with the synthetic administrator.
2. Approve the synthetic user if registration testing is needed.
3. Open Candidate Profiles and create the synthetic profile.
4. Open Job Descriptions and create the synthetic Senior Python Engineer job.
5. Open Generate Resume and submit the mock or live generation.
6. Observe pending/running/terminal status.
7. Open the resume preview and ATS evaluation.
8. Review blocking or warning findings.
9. Export PDF and DOCX only after an actual usable status.
10. Open the health page and explain LLM, RAG and MCP readiness.

## MCP demonstration

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator\backend
& ..\.venv\Scripts\python.exe -m scripts.mcp_demo
```

The demo uses only `examples/synthetic_resume_document.json`.

## Groq live generation

Do not use the previously exposed key. Configure a new key locally in `.env`,
then use the synthetic profile/job and resume demo.

```powershell
$env:LLM_PROVIDER = "groq"
$env:LLM_MODEL = "openai/gpt-oss-20b"
$env:RAG_ENABLED = "false"
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator\backend
& ..\.venv\Scripts\python.exe -m scripts.resume_demo
```

## Monitoring

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator
$env:GRAFANA_ADMIN_PASSWORD = "Synthetic-Local-Grafana-Password"
docker compose -f docker-compose.monitoring.yml up -d
```

Open Prometheus http://127.0.0.1:9090 and Grafana http://127.0.0.1:3000.

## Safe shutdown

```powershell
docker compose -f C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator\docker-compose.monitoring.yml down
docker compose -f C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator\docker-compose.yml down
```

Stop the local mock/real backend with Ctrl+C.
