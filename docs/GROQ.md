# Groq Provider

Groq is the preferred cloud provider. Ollama and mock providers remain explicit
alternatives.

## Configuration

```powershell
Set-Location C:\Users\chdiv\Desktop\LLMaxis\enterprise-ai-resume-generator
Add-Content -Path .env -Value "LLM_PROVIDER=groq"
Add-Content -Path .env -Value "LLM_MODEL=openai/gpt-oss-20b"
Add-Content -Path .env -Value "GROQ_API_KEY="
```

Edit `.env` locally to add the key. Never log or commit the key.

## Verified models

The account model list contained both:

- `openai/gpt-oss-20b`
- `openai/gpt-oss-120b`

## Benchmarks

Synthetic structured benchmark:

| Model | Duration | Input tokens | Output tokens |
|---|---:|---:|---:|
| openai/gpt-oss-20b | 0.266 s | 256 | 119 |
| openai/gpt-oss-120b | 0.437 s | 256 | 84 |

The live synthetic end-to-end run used `openai/gpt-oss-20b`.

## Actual account probe

The probe returned:

- 100 request-window limit
- 96 requests remaining
- 8,000 tokens per minute
- 7,905 tokens remaining

These values are provider-reported at one probe time and may change.

## Live generation

The real Groq generation completed in 11.687 seconds, used 4 LLM calls, 0
retries and 0 completed revisions. It returned `completed`, with an internal
ATS alignment score of 52.5 and reviewer warning-level factual limitations.

MCP live export produced:

- PDF: 2,252 bytes
- DOCX: 37,075 bytes
