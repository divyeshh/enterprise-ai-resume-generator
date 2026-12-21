# ResumeForge AI API

## Phase 2 endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Application name, version and status |
| GET | `/api/v1/health` | Health status |
| GET | `/api/v1/health/llm` | Report configured Ollama/mock readiness |
| GET | `/api/v1/health/rag` | Report RAG, embedding and vector-store readiness |
| POST | `/api/v1/auth/register` | Create an unapproved standard user |
| POST | `/api/v1/auth/login` | Obtain a bearer token |
| GET | `/api/v1/auth/me` | Return the authenticated user |
| GET | `/api/v1/auth/protected` | Verify bearer authentication |
| GET | `/api/v1/admin/users` | List users; administrator only |
| PATCH | `/api/v1/admin/users/{user_id}/approval` | Approve or revoke approval; administrator only |
| POST | `/api/v1/profiles` | Create an owned candidate profile |
| GET | `/api/v1/profiles` | List owned candidate profiles |
| GET | `/api/v1/profiles/{profile_id}` | Retrieve an owned candidate profile |
| PATCH | `/api/v1/profiles/{profile_id}` | Safely update an owned candidate profile |
| DELETE | `/api/v1/profiles/{profile_id}` | Delete an unreferenced candidate profile |
| POST | `/api/v1/jobs` | Create an owned job description |
| GET | `/api/v1/jobs` | List owned job descriptions |
| GET | `/api/v1/jobs/{job_id}` | Retrieve an owned job description |
| PATCH | `/api/v1/jobs/{job_id}` | Safely update an owned job description |
| DELETE | `/api/v1/jobs/{job_id}` | Delete an unreferenced job description |
| GET | `/api/v1/resumes` | List owned resume records |
| GET | `/api/v1/resumes/{resume_id}` | Retrieve an owned resume record |
| DELETE | `/api/v1/resumes/{resume_id}` | Delete an owned resume record |
| GET | `/api/v1/resumes/{resume_id}/export/pdf` | Download a validated resume PDF |
| GET | `/api/v1/resumes/{resume_id}/export/docx` | Download a validated resume DOCX |
| GET | `/api/v1/health/mcp` | Report MCP server/tool readiness |
| POST | `/api/v1/resumes/generate` | Accept an owned profile/job and start bounded generation |

## Windows PowerShell examples

Register a synthetic user:

```powershell
$body = @{
    full_name = "Synthetic User"
    email = "synthetic@example.com"
    password = "Synthetic123!"
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/auth/register" -ContentType "application/json" -Body $body
```

Login:

```powershell
$body = @{
    email = "synthetic@example.com"
    password = "Synthetic123!"
} | ConvertTo-Json
$login = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/auth/login" -ContentType "application/json" -Body $body
$headers = @{ Authorization = "Bearer $($login.access_token)" }
```

Call protected endpoints:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/auth/me" -Headers $headers
```

## Authentication behavior

- Public registration always creates `role=user` and `is_approved=false`.
- A user must be active and approved to log in.
- Login failures return generic invalid-credential responses where appropriate.
- All protected routes require `Authorization: Bearer <token>`.
- Swagger UI supports bearer authentication through its Authorize control.

## Phase 3 profile and job examples

Synthetic Swagger examples are available in:

- `examples/synthetic_candidate_profile.json`
- `examples/synthetic_job_description.json`

Profile and job resources are owned by the authenticated user. Client-supplied user IDs are not accepted. Cross-user profile, job and resume IDs return 404 to reduce resource enumeration.

Profiles and job descriptions cannot be deleted while referenced by a resume. The API returns 409 Conflict in that case. This preserves source reproducibility snapshots stored on each resume.

## Phase 7 MCP export

Exports require an authenticated, active and approved user. The resume must belong to the user and contain validated `resume_json`. Pending and running records return 409. `needs_review` records require `acknowledge_review=true`.

```powershell
Invoke-WebRequest `
    -Uri "http://127.0.0.1:8000/api/v1/resumes/<resume-id>/export/pdf" `
    -Headers @{ Authorization = "Bearer $token" } `
    -OutFile "synthetic_resume.pdf"
```

## Phase 4 local LLM health

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/health/llm"
```

The endpoint reports provider/model readiness and returns 503 if the configured Ollama server or model is unavailable. It does not expose the configured base URL.
