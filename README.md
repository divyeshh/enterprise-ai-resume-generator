# ResumeForge AI

ResumeForge AI is a production-style, zero-cost Enterprise AI Resume Generator Agent. It accepts candidate evidence and a target job description, analyzes candidate qualifications, performs explainable ATS-oriented optimization, generates a resume without inventing facts, reviews the result, and prepares structured JSON for PDF and DOCX export.

The repository is currently in **Phase 1**. A minimal FastAPI backend and project documentation are implemented; authentication, databases, LLM providers, agents, RAG, MCP, frontend functionality and monitoring are intentionally not implemented yet.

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

Phase 1 currently has two passing endpoint tests and Ruff lint configuration.

## Configuration

Application settings are loaded from environment variables and a local `.env` file. `.env` is ignored by Git and must not contain real secrets.

## Security and cost policy

- Never commit credentials, personal resume data, generated resumes or databases.
- Use only free and open-source frameworks and local LLM infrastructure.
- The planned default runtime is Ollama with a configurable local model.
- Commercial inference providers are not a default or automatic fallback.
