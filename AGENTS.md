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