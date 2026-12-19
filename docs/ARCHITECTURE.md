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
