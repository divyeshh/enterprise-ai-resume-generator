# ResumeForge AI Phase 11 Acceptance Evidence

## Key and privacy gate

The key previously exposed in chat was removed from local `.env`; it must be
revoked and replaced before live Groq testing. The final repository contains no
Secret-prefix pattern in tracked files.

Cloud prompts remove candidate contact details and send only experience,
skills, projects, education and target-role evidence. The stored resume and
document export remain local application data.

## Live Groq evidence

- Provider: Groq
- Model: openai/gpt-oss-20b
- Terminal status: completed
- Generation duration: 11.687 seconds
- LLM calls: 4
- Retries: 0
- Revisions: 0
- ATS alignment: 52.5
- PDF size: 2,252 bytes
- DOCX size: 37,075 bytes

## Model benchmark

| Model | Duration | Input | Output |
|---|---:|---:|---:|
| openai/gpt-oss-20b | 0.484 s | 256 | 106 |
| openai/gpt-oss-120b | 0.484 s | 256 | 106 |

The identical durations should not be treated as a quality comparison. Both
strict synthetic requests were successful, and only 20b was used for the complete
live workflow.

## Browser acceptance

The mock Playwright suite passed 3 tests. The dedicated complete generation test
was kept in the Playwright source and requires a separately seeded mock backend.

Real Groq browser generation was not re-run after the key was revoked and removed.

## Deployment

PostgreSQL, backend and frontend Docker services were verified. Mock Docker
acceptance and MCP fixture exports passed. Full live browser generation remains
blocked until a genuine replacement key is configured locally.
