# ResumeForge AI

ResumeForge AI is an enterprise-style AI resume generator. Phase 1 provides only the initial project structure and a minimal FastAPI backend with health endpoints.

## Phase 1 structure

```text
enterprise-ai-resume-generator/
├── backend/                 # FastAPI application
│   ├── app/
│   │   ├── api/v1/
│   │   └── core/
│   └── tests/
├── frontend/                # Reserved for the React interface
├── mcp-server/              # Reserved for document-generation tools
├── knowledge-base/          # Reserved for curated RAG documents
├── monitoring/              # Reserved for Prometheus and Grafana
├── docs/                    # Architecture and project documentation
└── tests/                   # Reserved for cross-component tests
```

## Prerequisites

- Windows
- Python 3.12
- The existing project virtual environment at `.venv`

## Setup

From the repository root:

```powershell
Copy-Item .env.example .env
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -e ".\backend[test]"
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
```

## Configuration

Application settings are loaded from environment variables and a local `.env` file. `.env` is ignored by Git and must not contain real secrets.
