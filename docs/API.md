# ResumeForge AI API

## Phase 2 endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Application name, version and status |
| GET | `/api/v1/health` | Health status |
| POST | `/api/v1/auth/register` | Create an unapproved standard user |
| POST | `/api/v1/auth/login` | Obtain a bearer token |
| GET | `/api/v1/auth/me` | Return the authenticated user |
| GET | `/api/v1/auth/protected` | Verify bearer authentication |
| GET | `/api/v1/admin/users` | List users; administrator only |
| PATCH | `/api/v1/admin/users/{user_id}/approval` | Approve or revoke approval; administrator only |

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
