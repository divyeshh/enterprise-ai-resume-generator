# Planned ResumeForge AI Architecture

## Overview

The planned flow is:

```text
React UI -> FastAPI -> Authentication and Authorization -> LangGraph Orchestrator
  -> Profile Analyzer Agent
  -> ATS Optimization Agent
  -> Resume Writer Agent
  -> Reviewer Agent
  -> Validated Structured JSON
  -> PDF/DOCX Export through MCP
```

Logging, monitoring, error handling, security, request tracing and configuration apply across these layers.

## Phase 1 boundaries

Phase 1 is intentionally limited to a minimal FastAPI service and project scaffolding. Authentication, databases, LLM providers, agents, RAG, MCP, the frontend and monitoring are reserved for later phases.

## Phase 2 implementation

Phase 2 adds:

- SQLAlchemy 2.x engine and session dependencies.
- SQLite local development and testing.
- PostgreSQL-compatible `DATABASE_URL` support.
- Alembic migrations.
- A normalized, indexed `users` table.
- Argon2 password hashing.
- PyJWT bearer authentication.
- Standard-user registration and administrator approval.
- Role-based authorization.
- Correlation IDs, security headers, body limits and local rate limiting.
- JSON structured audit logging.

## Phase 3 implementation

Phase 3 adds:

- Pydantic candidate profile, job description and fixed resume document schemas.
- SQLAlchemy `candidate_profiles`, `job_descriptions` and `resumes` models.
- Generic JSON columns that compile as SQLite JSON or PostgreSQL JSON on supported databases.
- User foreign keys with cascading user deletion and restricted profile/job deletion when resumes reference them.
- Profile/job/ resume snapshots for reproducible generation records.
- Authenticated profile, job and resume CRUD with derived user ownership.
- Internal resume creation and status update services; public clients cannot set internal status or fabricated AI results.
- Synthetic profile and job examples for Swagger and tests.

## Phase 6 implementation

Phase 6 adds local RAG:

- Original Markdown knowledge documents in `knowledge_base/`.
- Heading-aware, paragraph-preserving deterministic chunking.
- Sentence Transformers CPU embeddings using `all-MiniLM-L6-v2`.
- Persistent ChromaDB storage using cosine distance.
- Typed retrieval with Top-K, threshold and 500-token context budget.
- Retrieval provenance in internal generation execution metadata.
- Supporting retrieval for ATS, Writer and Reviewer only.
- A safe RAG readiness endpoint.

RAG is optional. If unavailable, generation remains degraded and no retrieval provenance should claim that retrieval occurred.

## Phase 5 implementation

Phase 5 adds exactly four primary agents:

- Profile Analyzer
- ATS Optimizer
- Resume Writer
- Reviewer

LangGraph connects these nodes with conditional writer/reviewer routing and a two-revision limit. Generation state contains snapshots, typed analyses, status, safe errors and execution metadata. The in-process executor has a bounded queue, deadline and call budget. Active generations cannot be deleted.

## Phase 7 implementation

Phase 7 adds:

- Official MCP SDK stdio server under `mcp_server/`.
- Real `generate_resume_pdf` and `generate_resume_docx` tools.
- Shared ReportLab/python-docx rendering logic.
- Typed export requests and bounded base64 MCP responses.
- FastAPI MCP client discovery and invocation.
- Authenticated ownership-controlled PDF/DOCX export routes.
- Explicit `needs_review` acknowledgment.
- No-store private document responses.
- Safe export logging and MCP health reporting.

## Phase 8 implementation

Phase 8 adds a React 19, TypeScript and Tailwind SPA using Vite. TanStack Query manages API
data and polling, React Hook Form and Zod validate forms, and React Router provides protected
application routes. The frontend stores JWTs only in memory and clears the query cache on logout.

The browser communicates with FastAPI through a configurable API base URL. It provides dashboard,
profile, job, generation, resume, health and admin views. Local generation is polled at 4-second
intervals and terminal statuses stop polling.

## ATS score formula

The internal alignment heuristic uses 70 percent for required skills and 30 percent for preferred skills. The final score is from 0 to 100 and is not an employer ATS score or hiring probability.

## Phase 4 implementation

Phase 4 adds:

- Pydantic settings for provider, model, context, timeout, output and concurrency limits.
- A typed asynchronous `LLMProvider` interface.
- A real Ollama chat provider using HTTPX and Ollama structured `format` output.
- A deterministic explicit mock provider.
- Pydantic structured JSON generation, bounded corrective retries and typed failures.
- Application-lifecycle provider reuse and cleanup.
- Safe Ollama readiness reporting.
- A synthetic local inference demonstration script.

## Planned components

- `backend/app/api/`: versioned HTTP routes.
- `backend/app/core/`: environment configuration and shared infrastructure.
- `backend/app/agents/`: typed profile, ATS, writer and reviewer agent implementations.
- `backend/app/orchestrator/`: LangGraph workflow coordination and bounded revision routing.
- `backend/app/services/`: business operations independent of HTTP routes.
- `backend/app/schemas/`: Pydantic input and output contracts.
- `backend/app/rag/`: retrieval and curated knowledge-base integration.
- `backend/app/export/`: validated resume export orchestration.
- `mcp-server/`: MCP tools for safe PDF and DOCX document generation.
- `knowledge-base/`: resume templates and professional writing guidelines.
- `frontend/`: React, TypeScript and Tailwind interface.
- `monitoring/`: Prometheus and Grafana configuration.

## Planned security boundaries

The application will validate requests at the API boundary, authenticate private endpoints, enforce ownership, and treat candidate data, job descriptions, uploads and retrieved documents as untrusted. Secrets will remain in environment variables. Export paths and MCP tools will be constrained at the application boundary.
