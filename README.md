# ResumeForge AI

ResumeForge AI is a production-style, zero-cost Enterprise AI Resume Generator Agent. It accepts candidate evidence and a target job description, analyzes candidate qualifications, performs explainable ATS-oriented optimization, generates a resume without inventing facts, reviews the result, and prepares structured JSON for PDF and DOCX export.

The repository is undergoing **Phase 13 product-quality work**. It includes FastAPI, PostgreSQL/SQLite persistence, authentication, structured candidate/job/resume schemas, local PDF/DOCX resume import, Groq/Ollama/mock providers, four LangGraph agents, local RAG, MCP PDF/DOCX export, React, Docker and local Prometheus monitoring. Grafana and Alertmanager are optional. Improved grounded writing and the remaining Phase 13 work are not yet complete.

### Internal ATS alignment

The consistency-v1 assessment consolidates exact normalized requirements, including
the explicit Postgres/PostgreSQL, AWS/Amazon Web Services, K8s/Kubernetes, and
JS/JavaScript aliases. Identical required and preferred requirements are counted as
required. Detailed requirements remain separate. A match requires an exact listed
candidate skill or employment/project technology; provider claims without that
evidence are uncertain. A provider-reported missing requirement without an explicit
match is marked missing from those lists, not proof that the candidate lacks it.

The existing weights are retained: required matches / required total × 70 plus
preferred matches / preferred total × 30. Missing and uncertain requirements earn no
credit. An empty category contributes zero, so a required-only assessment is capped at
70. This is an internal heuristic, not an employer ATS score; extracted requirements
may be incomplete, and semantic experience matching is not yet supported. Historical
assessments are recalculated for display from their saved candidate snapshots without
changing the original database records.

### Candidate resume upload

Regular users can open **Candidate Profiles** and choose **Upload resume** to import a PDF
or DOCX locally. The default limit is 5 MB. Import does not save a profile automatically:
contact, employment, skills, projects, education and certification fields are shown in the
structured review form for correction. The user must explicitly create or update the profile.
Scanned PDFs without extractable text are not supported. Document content is processed in
memory and is not stored as an uploaded file.

## Architecture

The planned end-to-end architecture is:

```text
React UI -> FastAPI -> Authentication and Authorization -> LangGraph Orchestrator
  -> Profile Analyzer Agent
  -> ATS Optimization Agent
  -> Resume Writer Agent
  -> Reviewer Agent
  -> Validated Structured JSON
  -> PDF/DOCX Export through MCP
```

Logging, monitoring, error handling, security and tracing will operate across every layer. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the component plan and [docs/PROGRESS.md](docs/PROGRESS.md) for implementation progress.

## Repository structure

```text
enterprise-ai-resume-generator/
├── backend/                 # FastAPI application
│   ├── app/
│   │   ├── api/v1/
│   │   └── core/
│   └── tests/
├── frontend/                # React interface
├── mcp_server/              # Official MCP stdio server and document tools
├── knowledge-base/          # Curated RAG documents
├── monitoring/              # Prometheus and optional Grafana/Alertmanager
├── docs/                    # Architecture and progress documentation
└── tests/                   # Cross-component tests — future phase
```

## Prerequisites

- Windows
- Python 3.12
- The existing project virtual environment at `.venv`

## Setup

Clone the repository and use the existing Python 3.12 virtual environment:

```powershell
Set-Location enterprise-ai-resume-generator
Copy-Item .env.example .env
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -e ".\backend[test,lint]"
```

## Phase 2 and Phase 3 database setup

Run migrations from the backend directory:

```powershell
Set-Location backend
& ..\.venv\Scripts\python.exe -m alembic upgrade head
```

To inspect migration state or return to an earlier revision:

```powershell
Set-Location backend
& ..\.venv\Scripts\python.exe -m alembic current
& ..\.venv\Scripts\python.exe -m alembic history
& ..\.venv\Scripts\python.exe -m alembic downgrade 20261219_001
& ..\.venv\Scripts\python.exe -m alembic upgrade head
```

Create the first administrator interactively:

```powershell
Set-Location backend
& ..\.venv\Scripts\python.exe -m scripts.init_admin
```

Environment variables can instead supply `ADMIN_FULL_NAME`, `ADMIN_EMAIL` and `ADMIN_PASSWORD`. Never commit an `.env` file or database containing real credentials.
For example, set them only in the current PowerShell process:

```powershell
$env:ADMIN_FULL_NAME = "Synthetic Administrator"
$env:ADMIN_EMAIL = "admin.synthetic@example.com"
$env:ADMIN_PASSWORD = "ChangeMe-Synthetic123!"
& ..\.venv\Scripts\python.exe -m scripts.init_admin
Remove-Item Env:ADMIN_FULL_NAME,Env:ADMIN_EMAIL,Env:ADMIN_PASSWORD
```

## Run the application

```powershell
Set-Location backend
& ..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open:

- API root: http://127.0.0.1:8000/
- Health: http://127.0.0.1:8000/api/v1/health
- Swagger: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

## Run tests

```powershell
Set-Location backend
& ..\.venv\Scripts\python.exe -m pytest
& ..\.venv\Scripts\python.exe -m ruff check app tests
```

Phase 7 normal tests pass with 59 tests; 2 live tests are skipped without opt-in flags.

## Local Ollama setup

Install Ollama separately, then verify the runtime:

```powershell
ollama list
Invoke-RestMethod -Uri "http://localhost:11434/api/tags"
```

Pulling or switching models is a manual choice. The default Phase 4 model is `qwen2.5:7b`; the smaller fallback is `qwen2.5:3b`.

```powershell
ollama pull qwen2.5:7b
```

Switch to the smaller model by setting only the environment variable:

```powershell
$env:LLM_PROVIDER = "ollama"
$env:LLM_MODEL = "qwen2.5:3b"
```

Run the real local inference demonstration:

```powershell
Set-Location backend
& ..\.venv\Scripts\python.exe -m scripts.llm_demo
```

Run the opt-in live pytest check:

```powershell
$env:LIVE_OLLAMA_TEST = "1"
& ..\.venv\Scripts\python.exe -m pytest tests/test_live_ollama.py -m live -q
Remove-Item Env:LIVE_OLLAMA_TEST
```

## Phase 5 resume generation

## Phase 6 RAG setup

Install and verify local RAG dependencies:

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator
& .\.venv\Scripts\python.exe -m pip install -e ".\backend[test,lint]"
& .\.venv\Scripts\python.exe -m pip check
```

Ingest the curated knowledge base with CPU MiniLM embeddings:

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator\backend
$env:RAG_ENABLED = "true"
$env:EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
$env:EMBEDDING_DEVICE = "cpu"
& ..\.venv\Scripts\python.exe -m scripts.rag_ingest
& ..\.venv\Scripts\python.exe -m scripts.rag_demo
```

Run opt-in live embedding test:

```powershell
$env:LIVE_RAG_TEST = "1"
& ..\.venv\Scripts\python.exe -m pytest tests/test_live_rag.py -m live -q
Remove-Item Env:LIVE_RAG_TEST
```

Run migrations and start the backend:

```powershell
Set-Location backend
& ..\.venv\Scripts\python.exe -m alembic upgrade head
& ..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

With an approved synthetic user, create a profile and job through Swagger, then submit:

```powershell
$headers = @{ Authorization = "Bearer $token" }
$body = @{
    candidate_profile_id = "<profile-id>"
    job_description_id = "<job-id>"
    resume_title = "Synthetic Senior Python Resume"
} | ConvertTo-Json
$accepted = Invoke-RestMethod `
    -Method Post `
    -Uri "http://127.0.0.1:8000/api/v1/resumes/generate" `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $body
Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/api/v1/resumes/$($accepted.generation_id)" `
    -Headers $headers
```

Run the real synthetic end-to-end demonstration:

```powershell
$env:LLM_PROVIDER = "ollama"
$env:LLM_MODEL = "qwen2.5:7b"
Set-Location backend
& ..\.venv\Scripts\python.exe -m scripts.resume_demo
```

## Phase 7 MCP export setup

Run the real MCP fixture demonstration:

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator\backend
& ..\.venv\Scripts\python.exe -m scripts.mcp_demo
```

Generated files are written to `generated_documents/` and ignored by Git.

With an authenticated approved user and a completed resume:

```powershell
$headers = @{ Authorization = "Bearer $token" }
Invoke-WebRequest `
    -Uri "http://127.0.0.1:8000/api/v1/resumes/<resume-id>/export/pdf" `
    -Headers $headers `
    -OutFile "synthetic_resume.pdf"

Invoke-WebRequest `
    -Uri "http://127.0.0.1:8000/api/v1/resumes/<resume-id>/export/docx" `
    -Headers $headers `
    -OutFile "synthetic_resume.docx"
```

For `needs_review` records with a valid review and no blocking factual issues, add `?acknowledge_review=true` only after the user has reviewed the draft. Resumes without a valid review or with blocking factual issues cannot be exported.

## Phase 8 frontend setup

Requirements: Node.js 24.2.0 and npm 11.3.0.

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator\frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Start the backend separately:

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator\backend
& ..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Frontend URL: http://127.0.0.1:5173

Validation commands:

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator\frontend
npm run typecheck
npm run lint
npm run test
npm run build
npx playwright install chromium
npm run test:e2e
```

## Configuration

Application settings are loaded from environment variables and a local `.env` file. The `.env` file is ignored by Git; keep its secrets local and never commit or log it. Process environment variables override the file.


Configure Groq locally only:

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator
notepad .env
```

Set `LLM_PROVIDER=groq`, `LLM_MODEL=openai/gpt-oss-20b`, and your local
`GROQ_API_KEY` in the editor without adding duplicate entries. An existing
`LLM_PROVIDER` process override takes precedence.

The benchmarked account reported:

- 100 requests in the account window
- 96 requests remaining at the probe
- 8,000 tokens per minute
- 7,905 tokens remaining at the probe

Both `openai/gpt-oss-20b` and `openai/gpt-oss-120b` were available.
The 20b model was selected for the live workflow. The 120b model is retained
as a configurable benchmark candidate.

Run the benchmark:

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator\backend
& ..\.venv\Scripts\python.exe -m scripts.groq_benchmark
```

Run live synthetic generation:

```powershell
$env:LLM_PROVIDER = "groq"
$env:LLM_MODEL = "openai/gpt-oss-20b"
$env:RAG_ENABLED = "false"
& ..\.venv\Scripts\python.exe -m scripts.resume_demo
```

The completed synthetic Groq live run returned `completed` in 11.687 seconds
with 4 LLM calls, no retries and no completed revisions. It exported a
2,252-byte PDF and a 37,075-byte DOCX. The result is synthetic and is not
proof of general resume-generation quality.

## Phase 10 Docker deployment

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

Shutdown preserves named volumes:

```powershell
docker compose down
```

Use `docker compose down -v` only to intentionally delete PostgreSQL, ChromaDB and
embedding-cache volumes.

## Local observability

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator
docker compose -f docker-compose.monitoring.yml up -d --no-build --pull never prometheus
docker compose -f docker-compose.monitoring.yml stop prometheus
```

The first command starts only Prometheus; the second stops it without deleting
its data. Prometheus scrapes FastAPI's `/metrics` endpoint at port 8000 and
evaluates the existing alert rules. Administrators can view bounded, predefined
metrics and sanitized active alerts in the React monitoring page. No external
alert notifications are delivered unless optional Alertmanager is running.
Unavailable metrics appear as `N/A`; token totals reflect only usage observed by
this application. The dashboard does not show account-wide quota.

Prometheus: http://127.0.0.1:9090. Backend metrics:
http://127.0.0.1:8000/metrics. See [docs/OBSERVABILITY.md](docs/OBSERVABILITY.md)
for optional Grafana and Alertmanager, security restrictions, and limitations.

## Security and cost policy

- Never commit credentials, personal resume data, generated resumes or databases.
- If an API key is pasted into chat, rotate it through the provider console before final deployment.
- Groq is the configured cloud provider; use its free tier without enabling
  billing. Cloud inference sends candidate content to the provider.
- Ollama and the deterministic mock provider remain configurable alternatives;
  there is no automatic paid-provider fallback.
