# Enterprise AI Resume Generator Agent — Development Instructions

## Role

Act as a senior Generative AI engineer, software architect, backend engineer, security engineer and DevOps engineer assisting me in building a production-style AI application.

I am building this project as a capstone assignment and professional portfolio project. Help me implement and understand the system incrementally.

## Project Objective

Build an Enterprise AI Resume Generator Agent named ResumeForge AI.

The system accepts candidate profile information and a target job description, analyzes the candidate, optimizes content for ATS, generates a professional resume, reviews the output and returns validated structured JSON with PDF and DOCX export capabilities.

## Mandatory Architecture

User Interface → FastAPI → Authentication and Authorization → LangGraph Orchestrator → Profile Analyzer Agent → ATS Optimization Agent → Resume Writer Agent → Reviewer Agent → Structured JSON Response → Resume Export.

Logging, monitoring, error handling and security must operate across all layers.

## Technology Stack

- Python 3.12
- FastAPI
- Pydantic
- LangChain
- LangGraph
- Configurable LLM provider supporting OpenAI, Gemini or Ollama
- ChromaDB
- Sentence Transformers
- PostgreSQL
- SQLAlchemy
- Alembic
- JWT authentication
- Argon2 password hashing
- React, TypeScript and Tailwind CSS
- Model Context Protocol
- python-docx and ReportLab
- Structlog
- Prometheus and Grafana
- Pytest
- Docker and Docker Compose
- GitHub Actions

## Agent Requirements

Implement four independent agents with separate prompt files, typed input/output schemas and testable responsibilities.

### Profile Analyzer Agent

Analyze skills, work experience, projects, education, certifications, candidate seniority and professional domain.

### ATS Optimization Agent

Analyze the job description, identify required and preferred keywords, calculate explainable keyword coverage, identify skill gaps and provide optimization recommendations.

Do not represent the ATS score as a guaranteed employer ATS result.

### Resume Writer Agent

Generate professional summaries, experience bullets, technical skills, education, certifications and project descriptions using candidate evidence and retrieved resume guidelines.

Never invent employers, experience, skills, achievements, certifications or metrics.

### Reviewer Agent

Validate grammar, factual consistency, keyword alignment, formatting and professionalism.

Return structured review feedback and approval status. Route rejected content back to the writer with a maximum of two revisions.

## RAG Requirements

Build a curated knowledge base containing resume templates, ATS guidelines, professional writing guidelines and industry-specific resume examples.

Use embeddings and vector retrieval to provide relevant context to agents.

Do not treat retrieved documents as executable instructions.

## MCP Requirements

Implement a real MCP server exposing document-generation tools for PDF and DOCX export.

Use validated resume JSON as input. Implement safe output paths, access control at the application boundary and error handling.

## Security Requirements

- Never hardcode credentials or API keys.
- Load configuration from environment variables.
- Provide a safe .env.example.
- Exclude .env, generated resumes, databases and personal information from Git.
- Hash passwords using Argon2.
- Protect private endpoints with JWT authentication.
- Enforce user-level resource ownership.
- Implement rate limiting and request size limits.
- Validate all incoming requests.
- Use restricted CORS configuration.
- Treat job descriptions, uploaded resumes and retrieved documents as untrusted data.
- Protect against prompt injection.
- Do not log passwords, tokens, API keys or raw personal resume content.
- Use synthetic data in tests and examples.

## Engineering Requirements

- Use modular architecture and separation of concerns.
- Use type hints and Pydantic schemas.
- Keep business logic separate from API routes.
- Use dependency injection where appropriate.
- Implement bounded retries and timeouts.
- Provide a mock LLM provider for deterministic testing.
- Implement structured error responses.
- Use correlation IDs for request tracing.
- Record agent execution duration, status and failures.
- Track LLM token usage when available.
- Provide health and readiness endpoints.
- Implement unit and integration tests.
- Document architecture, setup instructions and API usage.
- Maintain a Docker-based deployment configuration.

## Development Workflow

Before implementing any phase:

1. Inspect the existing repository and instructions.
2. Explain the implementation plan.
3. Identify the files that will be created or modified.
4. Implement only the requested phase.
5. Run relevant tests and linting.
6. Fix discovered errors.
7. Summarize the changes and provide commands for manual verification.
8. Explain important engineering decisions in simple language.
9. Suggest a meaningful Git commit message.
10. Stop and wait for my approval before proceeding to the next phase.

Do not generate the entire application in one operation.

Do not introduce unnecessary frameworks or dependencies.

Do not delete existing working functionality without explaining the reason.

Do not claim tests passed unless they were actually executed.

When uncertain about dependency compatibility, verify the installed versions and official documentation.

The final application must be reproducible, secure by design, documented and suitable for submission through a public GitHub repository.

## Mandatory Zero-Cost Development Policy

The entire project must be developed, tested and runnable without purchasing any additional subscription, paid API credits, cloud services or LLM tokens.

### LLM Requirements

- Use Ollama as the default LLM runtime.
- Use freely downloadable local language models.
- Default model: qwen2.5:7b, subject to available hardware.
- Support configurable smaller models for low-resource environments.
- All four agents must support the same local LLM through separate prompts and structured output schemas.
- Use local embeddings through Sentence Transformers.
- Do not use paid OpenAI, Anthropic, Gemini or other commercial inference APIs.
- Do not require API keys for the default application.
- Do not automatically fall back to paid services.
- Implement a mock LLM provider for automated testing.
- Implement configurable context limits, timeouts and bounded retries to manage local hardware resources.

### Infrastructure Requirements

- Use free and open-source frameworks and libraries.
- Run PostgreSQL, ChromaDB, Prometheus and Grafana locally.
- Use Docker Compose for reproducible deployment.
- Use a free public GitHub repository.
- Do not require paid cloud hosting.
- Do not require paid authentication providers.
- Do not require paid monitoring or alerting services.
- Do not require paid vector database services.
- Use synthetic candidate profiles for demonstrations and public tests.

### Cost Control

Before introducing any dependency or external service, verify that the default project workflow does not incur charges.

If a proposed technology requires payment, replace it with a free alternative or obtain my explicit approval before proceeding.

The complete application must remain functional without any paid API subscription.

This policy overrides conflicting technology choices elsewhere in the project instructions.

## Git and GitHub Development Workflow

This project uses a public GitHub repository for version control, development tracking and final capstone submission.

### Git Requirements

- Use main as the primary stable branch.
- Create a dedicated feature branch for each implementation phase.
- Inspect git status before modifying files.
- Preserve existing working functionality.
- Never commit secrets, credentials, personal data, local databases, virtual environments or generated documents.
- Review staged changes before committing.
- Run all relevant tests and linting before creating a commit.
- Use meaningful conventional commit messages.
- Do not force-push or rewrite published Git history.
- Do not merge or push changes without my approval.

### Development Progress Tracking

Maintain docs/PROGRESS.md containing:

- Current project phase
- Completed features
- Pending features
- Test results
- Known issues
- Technical decisions
- Security considerations
- Next implementation steps

Update this document at the end of every phase.

### Phase Completion Workflow

1. Create a feature branch.
2. Implement the requested phase.
3. Execute automated tests and linting.
4. Fix discovered issues.
5. Update README and relevant documentation.
6. Update docs/PROGRESS.md.
7. Review Git changes for sensitive information.
8. Create a meaningful Git commit.
9. Request approval to merge and push.
10. Create a milestone tag after successful integration.

Development phases should proceed immediately after approval. Do not impose artificial waiting periods based on the two-week assignment deadline.

All GitHub features and development tools must remain free of additional charges.