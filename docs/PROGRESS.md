# ResumeForge AI Development Progress

## Current phase

**Phase 11 — Groq Cloud Provider and Generation Stabilization**

Status: Complete

## Phase 11 live Groq evidence

- Groq provider is preferred and Ollama remains selectable.
- Both `openai/gpt-oss-20b` and `openai/gpt-oss-120b` were available.
- Final 20b benchmark: 0.484 seconds, 256 input and 106 output tokens.
- Final 120b benchmark: 0.484 seconds, 256 input and 106 output tokens.
- Account probe: 100 requests, 96 remaining, 8,000 TPM, 7,905 remaining.
- Live generation status: `completed`.
- Live generation duration: 11.687 seconds.
- Live LLM calls: 4.
- Live provider retries: 0.
- Live completed revisions: 0.
- ATS alignment: 52.5 internal heuristic.
- PDF export: 2,252 bytes.
- DOCX export: 37,075 bytes.
- Reviewer: approved; factual issues: warning-level synthetic verification
  limitations.
- PDF export: 2,252 bytes.
- DOCX export: 37,075 bytes.

Ollama was stopped during the Groq benchmark and live run.

## Phase 10 implementation evidence

- Docker application stack: PostgreSQL, migration, backend and frontend validated.
- Backend Docker image: built successfully.
- Frontend Docker image: 93.1 MB.
- Backend Docker image: approximately 10.9 GB.
- PostgreSQL 17.6: healthy and persistent.
- Migration tables: users, profiles, jobs, resumes and Alembic version present.
- Synthetic administrator: created successfully through the deployed container.
- PostgreSQL persisted one synthetic administrator, profile and job across restart.
- Host Ollama Docker connectivity: HTTP 200.
- Containerized MCP: PDF and DOCX tools discovered and executed successfully.
- Containerized live Ollama generation: failed with generation deadline exceeded.
- Live result status: failed with no usable resume JSON.
- Per-agent live durations: Profile 86.268s, ATS 127.328s, Writer 325.645s,
  Reviewer 143.864s, revision Writer 172.195s.
- Live provider calls: 6 LLM calls, 0 retries, 1 revision metadata state.
- Docker resource sample: backend 116.9 MiB, frontend 12.11 MiB,
  PostgreSQL 40.9 MiB.
- Monitoring and application Compose configurations validated.

## Phase 9 completed features

- Added prometheus-client metrics registry and `/metrics`.
- Added normalized HTTP instrumentation.
- Added generation, agent, provider, RAG and MCP metric instrumentation.
- Added Prometheus, Alertmanager, Grafana and local receiver Compose configuration.
- Added four Grafana dashboards and five initial alert rules.
- Added synthetic firing/resolved receiver validation.

## Phase 10 deployment evidence

- Backend image: built successfully.
- Frontend image: built successfully.
- Backend image size: approximately 10.9 GB.
- Frontend image size: approximately 93.1 MB.
- PostgreSQL image: postgres 17.6.
- PostgreSQL tables: `alembic_version`, `users`, `candidate_profiles`,
  `job_descriptions`, `resumes`.
- PostgreSQL persisted one synthetic administrator, one profile and one job
  across backend restart.
- Backend container health: healthy.
- Frontend container health: healthy.
- PostgreSQL container health: healthy.
- Frontend proxy: `/` and `/api/v1/health` served successfully.
- Docker-to-host Ollama: HTTP 200.
- MCP inside backend container: both tools discovered and fixture PDF/DOCX
  exports succeeded.
- MCP PDF: 2,212 bytes, 1 page.
- MCP DOCX: 37,049 bytes.
- Live Ollama generation: failed with generation deadline exceeded.
- Live terminal status: `failed`.
- Live agent metadata reached Profile Analyzer, ATS Optimizer, Writer,
  Reviewer and one revision Writer call.
- Live result contained no usable `resume_json`, ATS evaluation or reviewer
  payload.
- Docker resource sample: backend 116.9 MiB, frontend 12.11 MiB,
  PostgreSQL 40.9 MiB; Ollama 5.1 GB with 100% CPU.

## Phase 8 completed features

- Added React, TypeScript, Vite and Tailwind frontend.
- Added typed API client and in-memory JWT session storage.
- Added login, registration, protected layout and admin route guards.
- Added dashboard, profiles, jobs, generation, resume history/detail, health and admin pages.
- Added TanStack Query generation polling at 4-second intervals.
- Added resume preview, ATS summary, review findings and MCP download controls.
- Added Vitest unit tests and Playwright browser tests.
- Added exact 32 GB hardware documentation.

## Phase 8 validation

- Node.js: 24.2.0
- npm: 11.3.0
- Frontend unit test: 1 passed.
- Playwright: 3 passed.
- Frontend typecheck: passed.
- Frontend lint: passed.
- Frontend production build: passed.
- Backend tests: 60 passed, 2 skipped.
- Browser integration used a dedicated mock-LLM SQLite database.

## Live hardware diagnostic

- Usable RAM: 31.65 GB.
- Memory before Ollama: 5.56 GB free.
- Memory after Ollama: 4.35 GB free.
- Loaded model: `qwen2.5:7b`.
- Processor: 100% CPU.
- Context: 4096.
- Text generation: 15.672 seconds, 33 input and 32 output tokens.
- Structured synthetic extraction: 9.188 seconds, 60 input and 43 output tokens.
- Retries: 0.

## Phase 6 failure diagnosis

Confirmed:

- The RAG live writer call could exceed the 180-second provider timeout.
- Ollama response retries were bounded but could consume more of the overall deadline.
- Revision 2 and RAG-expanded prompts increased context and generation duration.
- The Phase 6 executor stored only the terminal result and could replace a usable validated draft with null on timeout.
- The live status was `failed`, not `needs_review`, because no usable terminal result was retained.

Remaining hypotheses:

- Heavier RAG and local CPU contention may increase Writer latency.
- Larger writer schemas or repeated revision instructions may increase output duration.
- A 3B model was not benchmarked in this phase.

## Phase 7 completed features

- Preserved schema-valid resume drafts across later generation failures.
- Added accurate requested/completed revision metadata.
- Added a 600/900-second configurable generation deadline and safe timeout metadata.
- Added real official MCP SDK stdio tools for PDF and DOCX export.
- Added ReportLab and python-docx rendering.
- Added authenticated ownership-checked export routes.
- Added needs-review acknowledgement handling.
- Added MCP health reporting and export logging.

## Phase 7 live MCP verification

- MCP tools discovered: `generate_resume_pdf`, `generate_resume_docx`.
- PDF size: 2,212 bytes.
- PDF pages: 1.
- PDF generation duration: approximately 1.25 seconds.
- DOCX size: 37,049 bytes.
- DOCX generation duration: approximately 1.17 seconds.
- Synthetic candidate facts and source employer were present in both formats.

## Phase 7 test results

- Final normal test count: 60 passed, 2 skipped.
- Ruff: passed.
- `pip check`: no broken requirements.
- Export tests: PDF text extraction, DOCX reopening, MCP discovery, MCP tool invocation and ownership/status checks passed.

## Phase 6 completed features

- Added ChromaDB and Sentence Transformers dependencies.
- Added 18 synthetic original knowledge documents.
- Added safe Markdown/text loading and deterministic chunking.
- Added local CPU MiniLM embeddings and mock embeddings.
- Added persistent cosine-similarity Chroma storage.
- Added idempotent ingestion and retrieval provenance.
- Added ATS, Writer and Reviewer retrieval integration.
- Added `/api/v1/health/rag`.

## Phase 6 live retrieval results

- Embedding model: `sentence-transformers/all-MiniLM-L6-v2`
- Embedding dimension: 384
- Documents: 18
- Chunks: 55
- First ingestion duration: 8.422 seconds
- Repeated ingestion duration: 0.547 seconds
- Collection fingerprint: `c8f12b3827ce950b2019335905430d21c7ce50ae76cc85de7a381434f4c8e600`
- Labeled retrieval sample count: 3
- Hit@3: 1.0

## Phase 5 versus live RAG generation

- Baseline status: `needs_review`
- Baseline duration: approximately 452 seconds
- Baseline LLM calls: 6
- Baseline revisions: 2
- RAG status: `failed`
- RAG duration: 900.469 seconds
- RAG completed revisions: 1
- RAG provider retries: 1 timeout and 1 schema-validation retry observed in the run logs
- RAG generation reached the Writer, Reviewer and revision Writer but the 900-second deadline ended before final review.
- RAG did not improve or complete the sample result. The result is not evidence of general RAG quality.

## Phase 5 completed features

- Added LangGraph 0.6 orchestration.
- Added typed Profile Analyzer, ATS Optimizer, Resume Writer and Reviewer agents.
- Added deterministic experience merging and ATS alignment scoring.
- Added conditional review/revision routing with two revisions.
- Added snapshot-based generation persistence and in-process bounded executor.
- Added `POST /api/v1/resumes/generate`.
- Added active-generation deletion protection.
- Added synthetic live end-to-end demonstration script.

## Phase 5 test results

- Normal test command: `python -m pytest -q` from `backend/`
- Result: `44 passed, 1 skipped`
- Ruff command: `python -m ruff check app tests scripts`
- Result: `All checks passed`
- LangGraph: successful and revision-limit execution tests passed.
- Real Ollama end-to-end result: reached `needs_review` after two revisions.
- Real total generation duration: approximately 452 seconds.
- Real agent calls: 6 total — two profile/writer/reviewer cycles.
- Real agent durations: Profile 43.141s, ATS 71.609s, Writer 142.188s, Reviewer 45.578s, Revision Writer 123.922s, Revision Reviewer 25.672s.
- Real token totals: 442/233, 877/331, 1010/659, 1206/191, 1182/614, 1170/132 input/output across calls.
- Provider/model: Ollama `qwen2.5:7b`.
- Context: 4096 tokens, output: 1024 tokens, deadline: 600 seconds.

## Phase 4 completed features

- Added environment-validated Ollama/mock provider configuration.
- Added typed provider, request, response and exception abstractions.
- Added asynchronous Ollama chat integration with structured JSON schema output.
- Added bounded retries, context-budget checks and concurrency limiting.
- Added explicit mock provider for deterministic tests.
- Added application lifecycle provider reuse and cleanup.
- Added `/api/v1/health/llm`.
- Added real local inference demonstration script.
- Added opt-in live Ollama pytest coverage.

## Phase 3 completed features

- Added Pydantic v2 candidate profile, job description and fixed resume schemas.
- Added candidate profile, job description and resume SQLAlchemy models.
- Added Alembic revision `20261219_002_phase3_resources`.
- Added authenticated owned CRUD endpoints for profiles and jobs.
- Added owned resume listing, retrieval and deletion endpoints.
- Added internal resume generation record and status update services.
- Added source profile/job snapshots for resume reproducibility.
- Added synthetic candidate and job examples.
- Added profile, job, resume, ownership and migration tests.

## Phase 1 completed features

- Inspected the Python 3.12.6 virtual environment.
- Created the modular monorepo directory structure.
- Added backend Python package initialization.
- Added `backend/pyproject.toml` with minimal FastAPI, Uvicorn, Pydantic Settings, Pytest and HTTPX dependencies.
- Added a FastAPI application factory in `backend/app/main.py`.
- Added centralized environment configuration in `backend/app/core/config.py`.
- Implemented `GET /`.
- Implemented `GET /api/v1/health`.
- Enabled Swagger UI, ReDoc and OpenAPI.
- Added `.gitignore`, `.env.example` and VS Code interpreter/debug configuration.
- Added README and architecture documentation.
- Added and ran root and health endpoint tests.
- Verified live API startup and OpenAPI paths.
- Completed a tracked-file and ignore-rule security review.

## Phase 3 test results

- Final test command: `python -m pytest -q` from `backend/`
- Result: `28 passed`
- Ruff command: `python -m ruff check app tests`
- Result: `All checks passed`
- Live verification: root, health and Swagger documentation returned successful responses.
- Migration smoke test: Phase 2 and Phase 3 migrations upgraded successfully.
- Migration downgrade/re-upgrade: covered by an isolated test database.
- Administrator smoke test: first administrator creation was successful and a second run was idempotent.
- Live verification: health, login, `/me` and administrator user listing succeeded.

## Phase 4 test results

- Normal test command: `python -m pytest -q` from `backend/`
- Result: `39 passed, 1 skipped`
- Ruff command: `python -m ruff check app tests scripts`
- Result: `All checks passed`
- Live Ollama tags: `qwen2.5:7b` was available.
- Live text generation: passed in 12.781 seconds with 33 input and 32 output tokens.
- Live structured extraction: passed in 11.844 seconds with 60 input and 43 output tokens.

## Technical decisions

- Python 3.12 is the supported runtime.
- FastAPI provides the HTTP application boundary.
- Pydantic Settings loads configuration from environment variables and `.env`.
- Test dependencies remain optional and limited to Pytest and HTTPX.
- Nested candidate/profile and resume content uses validated Pydantic JSON before SQLAlchemy persistence.
- Source snapshots preserve profile and job descriptions for generated resume records.
- Referenced candidate profiles and job descriptions are protected from deletion.
- Future implementation will proceed in separate approved phases.

## Security considerations

- `.env`, virtual environments, databases, generated PDFs/DOCX files, uploads and local model artifacts are excluded.
- The example environment file contains no credentials.
- Authentication, candidate data, job descriptions and resume records are user-owned.
- Tracked files must continue to be reviewed before each commit.

## Remaining phases

1. LangGraph orchestrator.
2. Profile Analyzer, ATS Optimization, Resume Writer and Reviewer agents.
3. Resume guidelines and RAG with ChromaDB and Sentence Transformers.
4. PDF and DOCX export plus the real MCP server.
5. React, TypeScript and Tailwind frontend.
6. Docker Compose, monitoring, CI/CD and deployment documentation.
7. Expanded end-to-end tests.

## Known issues

- PostgreSQL is supported by configuration but was not started in this phase.
- Resume generation endpoints are intentionally not implemented until orchestration.
- Model downloads and GPU/CPU requirements depend on the hardware chosen for a later Ollama phase.
