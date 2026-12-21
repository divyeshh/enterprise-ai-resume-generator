# ResumeForge AI Security

## Phase 2 controls

- Passwords use Argon2 through `pwdlib`.
- JWTs use PyJWT and an environment-configured secret and signing algorithm.
- Only `HS256`, `HS384` and `HS512` are accepted.
- Production rejects a missing, short or default JWT secret.
- Public registration cannot set an administrator role or approval state.
- Newly registered users are active but require approval.
- Login rejects inactive and unapproved accounts.
- Administrator endpoints require an approved, active administrator.
- CORS origins are explicitly configured.
- Request size limits use `Content-Length`.
- Registration and login use an in-memory fixed-window limiter.
- Correlation IDs and security response headers are added to responses.
- Centralized handlers return safe client-facing errors.
- Candidate profiles, job descriptions and resumes are filtered by authenticated user ID.
- Public profile and job payloads cannot set ownership or internal resume status.
- Source snapshots are used to preserve resume reproducibility.
- Public generation accepts only owned profile/job IDs and optional resume title.
- Prompt text, generated documents and candidate data are not logged.
- The graph uses two maximum writer revisions and a bounded inference-call budget.
- LangGraph state does not contain passwords or JWT values.
- Export routes require JWT authentication, active/approved status and resume ownership.
- MCP tools accept only validated resume JSON and an allowlisted template.
- Frontend JWT access tokens are stored in memory only and cleared by logout.
- Frontend route guards do not replace FastAPI authorization.
- Generated document downloads use authenticated binary requests and no-store headers.
- MCP responses are bounded and never logged as raw document bytes.
- `needs_review` exports require explicit user acknowledgment.
- Retrieved knowledge is untrusted and is separated from system instructions.
- Retrieval does not expose candidate or job records from the shared knowledge collection.
- Public endpoints do not accept unrestricted retrieval or ingestion paths.
- Ollama prompts and response metadata are never logged with candidate content.
- Mock inference is allowed only through explicit `LLM_PROVIDER=mock` configuration or test injection.
- Public APIs do not accept Ollama URLs, models or arbitrary generation prompts.

## Structured audit events

The application records registration, successful login, failed login, unauthorized access, administrator approval changes and application errors. Events include timestamps and available correlation IDs. Passwords, tokens, authorization headers and raw request bodies are never logged.

## Rate-limiter limitation

The in-memory limiter is suitable for one local development process. Multi-worker or distributed deployments require a shared limiter such as Redis.

## Secrets

Copy `.env.example` to `.env` and replace the development JWT secret before production use. `.env`, SQLite databases, virtual environments and generated documents are excluded by Git.

## Administrator bootstrap

The CLI refuses to promote or approve an existing public account. An existing administrator account is treated as an already initialized bootstrap and returns successfully. This prevents an account created by public registration from inheriting administrator privileges by reusing its email.

## JWT secret generation

On Windows PowerShell, generate a local secret without displaying or persisting it in source code:

```powershell
[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
```
