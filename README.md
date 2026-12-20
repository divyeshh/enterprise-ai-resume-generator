# ResumeForge AI

ResumeForge AI is a production-style, zero-cost Enterprise AI Resume Generator Agent. It accepts candidate evidence and a target job description, analyzes candidate qualifications, performs explainable ATS-oriented optimization, generates a resume without inventing facts, reviews the result, and prepares structured JSON for PDF and DOCX export.

The repository is currently in **Phase 6**. It includes the FastAPI foundation, SQLite/PostgreSQL-ready SQLAlchemy database, Alembic migrations, Argon2 authentication, candidate/job schemas, structured resume persistence, local Ollama/mock providers, four LLM agents and a LangGraph generation workflow. RAG, MCP, frontend functionality and monitoring are intentionally not implemented yet.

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
├── frontend/                # React interface — future phase
├── mcp-server/              # MCP document tools — future phase
├── knowledge-base/          # Curated RAG documents — future phase
├── monitoring/              # Prometheus and Grafana — future phase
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

Phase 4 currently includes 39 normal tests plus an opt-in live Ollama test.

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

## Configuration

Application settings are loaded from environment variables and a local `.env` file. `.env` is ignored by Git and must not contain real secrets.

## Security and cost policy

- Never commit credentials, personal resume data, generated resumes or databases.
- Use only free and open-source frameworks and local LLM infrastructure.
- The planned default runtime is Ollama with a configurable local model.
- Commercial inference providers are not a default or automatic fallback.
