# ResumeForge AI Testing

## Backend

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator\backend
& ..\.venv\Scripts\python.exe -m pytest -q
& ..\.venv\Scripts\python.exe -m ruff check app tests scripts mcp_server
& ..\.venv\Scripts\python.exe -m pip check
& ..\.venv\Scripts\python.exe -m scripts.mcp_demo
```

## Frontend

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator\frontend
npm run typecheck
npm run lint
npm run test
npm run build
npx playwright install chromium
npm run test:e2e
```

## Docker

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator
$env:POSTGRES_PASSWORD = "Synthetic-Strong-Local-Password"
$env:JWT_SECRET = "Synthetic-JWT-Secret-At-Least-32-Characters"
$env:GRAFANA_ADMIN_PASSWORD = "Synthetic-Grafana-Password"
docker compose config --quiet
docker compose build backend frontend
docker compose up -d postgres migrate backend frontend
docker compose ps
```
