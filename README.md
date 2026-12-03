<img src="frontend/public/mark.svg" width="56" alt="Aureon logo">

# AUREON — Enterprise Agentic AI & Risk Intelligence Platform

**Transforming complex enterprise information into evidence-driven intelligence.**

![React](https://img.shields.io/badge/UI-React-202126)
![TypeScript](https://img.shields.io/badge/Frontend-TypeScript-3178C6)
![FastAPI](https://img.shields.io/badge/API-FastAPI-007F73)
![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-333333)
![MySQL](https://img.shields.io/badge/Data-MySQL%20%7C%20TiDB-405D74)

## Product Overview

Aureon is an enterprise-oriented multi-agent AI platform for converting business documents into structured findings, actionable risk assessments, and evidence-backed executive reports.

**Business problem.** Risk analysts need to reconcile scattered documents, explain how each claim follows from its evidence, and document who approved the final assessment.

**Approach.** Aureon retrieves workspace-scoped evidence, runs a six-stage LangGraph workflow, and sends the assessment to an independent reviewer. The report retains its citations, review decision, and release record.

## Core Capabilities

| Capability | Implementation |
| --- | --- |
| Document intelligence | Validated ingestion, extraction, sentence-aware chunking, indexing, preview, and re-indexing. The standard runtime supports PDF, DOCX, TXT, and CSV. The hosted portfolio runtime accepts bounded UTF-8 TXT and CSV. |
| Evidence retrieval | Workspace-scoped FAISS ranking with lexical embeddings or optional CPU sentence embeddings. Evidence carries the source filename and available page or section information. |
| Risk assessment | Findings include severity, mitigation recommendations, and source excerpts. Demo Mode is deterministic and explicitly labeled. Live execution requires a configured provider. |
| Human oversight | A reviewer can approve, reject, or request revision with a recorded decision. Revision creates a new linked run. PDF release requires independent approval. |
| Authentication and authorization | Argon2 password hashes, short-lived JWT access tokens, rotating refresh sessions, and workspace-level administrator, analyst, reviewer, and viewer roles. |
| Workspace isolation and traceability | The API scopes documents, runs, reports, and audit entries to authorized workspace memberships. Audit entries record activity with actor, target, outcome, and timestamp where available. |

## Application Screenshots

![Crimson Noir public landing page](docs/screenshots/landing-1440.png)

![Workspace dashboard after a local synthetic assessment and review](docs/screenshots/dashboard-1440.png)

[Mobile light-theme dashboard](docs/screenshots/dashboard-390-light.png)

## System Architecture

```mermaid
flowchart LR
    UI["React and TypeScript"] --> API["FastAPI"]
    API --> DATA[("MySQL or TiDB")]
    API --> JOB["Celery and Redis or database-backed jobs"]
    JOB --> GRAPH["LangGraph"]
    GRAPH --> SEARCH["FAISS retrieval"]
    SEARCH --> DATA
    GRAPH --> MODEL["Groq, OpenAI adapter, or Demo Mode"]
    GRAPH --> DATA
    API --> PDF["Approved executive PDF"]
```

| Layer | Technology |
| --- | --- |
| Interface | React, TypeScript, Vite, Tailwind CSS, Recharts, React Flow |
| API and data | Python, FastAPI, SQLAlchemy, Alembic, MySQL, TiDB compatibility profile |
| Agent orchestration | LangGraph, Groq and optional OpenAI adapters, deterministic Demo Mode |
| Retrieval and reporting | FAISS, optional Sentence Transformers, PyMuPDF, python-docx, ReportLab |
| Runtime and verification | Docker Compose, Redis and Celery in the standard profile, Vitest, Pytest, Playwright, GitHub Actions |

## Agent Orchestration

```mermaid
flowchart LR
    O["Orchestrator"] --> D["Document Intelligence"]
    D --> R["Research"]
    R --> A["Analysis"]
    A --> V["Verification"]
    V --> G["Report Generation"]
    G --> H{"Independent human review"}
    H -->|Approve| P["PDF release"]
    H -->|Reject| X["Recorded rejection"]
    H -->|Request revision| N["Author can submit a linked run"]
```

Verification checks that the quoted text occurs in a retrieved source. Reviewers assess whether the source supports the claim and whether the proposed severity and mitigation are appropriate.

## Security, Governance, and Database Design

MySQL persists workspace membership, document metadata and chunks, workflow stages, reviewer decisions, and audit activity. Hosted document bytes and embeddings can persist in the database across restarts. FAISS is rebuilt from scoped data and does not require a separate index volume.

The API enforces workspace and role checks. Hosted profiles use secure cookies and explicit trusted origins. The production profile supports malware scanning before document parsing. The hosted portfolio profile restricts uploads to inert text formats. A live model receives selected evidence and has no action tools. [Security and Governance](docs/SECURITY.md) · [Database Design](docs/DATABASE_DESIGN.md) · [API Reference](docs/API_REFERENCE.md)

## Installation and Local Development

Start Docker Desktop and run the following from the repository root in PowerShell.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

Open the [local frontend](http://localhost:5173) and [Swagger UI](http://localhost:8000/docs). Compose builds the services and applies Alembic migrations. Start with [synthetic demonstration data](sample-data/). Register two accounts, add the second as a reviewer, upload `operational-risk.txt`, submit an assessment, and approve it as the reviewer before downloading the PDF.

Use [.env.example](.env.example) as the configuration reference. The startup script creates local secrets if the ignored `.env` does not exist. Keep `AI_PROVIDER=demo` for deterministic testing or configure `AI_PROVIDER=groq`, `GROQ_API_KEY`, and optionally `GROQ_MODEL`. Never include provider credentials in browser configuration.

## Testing and Quality Assurance

The publication check recorded **40 passing backend tests**, **2 passing Vitest tests**, and **2 passing Playwright tests**. One isolated database fixture was skipped in that run. Production build, lint, and migration checks passed. Hosted inference and hosted end-to-end verification remain pending. [Test Report](docs/TEST_REPORT.md)

Use `scripts/install.ps1` for local development dependencies and `scripts/test.ps1` for the container test suites. The hosted portfolio guide includes the isolated TiDB and browser test commands.

## Cloud Deployment Architecture

| Runtime profile | Topology |
| --- | --- |
| Local development | Docker Compose with frontend, FastAPI, MySQL, Celery, and Redis |
| Hosted portfolio | Vercel with a same-origin API rewrite, Render with an embedded database-backed job runner, TiDB Cloud Starter, and Groq |
| Production reference | Vercel with Railway services for FastAPI, Celery, MySQL, Redis, and ClamAV |

## Deployment Considerations

The hosted portfolio service can suspend while idle. Queued work resumes when the service wakes, and interrupted attempts are bounded. Enrollment requires a code. The text-only profile accepts files up to 16 KiB and 12 documents per workspace. Provider quotas and service capacity can limit workload. Hosted TLS, cookie behavior, and the public approval-to-PDF path must be verified before listing a live deployment.

[Cloud Deployment Guide](docs/PORTFOLIO_DEPLOYMENT.md) · [Production Reference](docs/DEPLOYMENT.md) · [Operational Status](docs/IMPLEMENTATION_STATUS.md)

## Project Structure

| Path | Responsibilities |
| --- | --- |
| `frontend/` | Public pages and authenticated workspace |
| `backend/` | API, orchestration, runtime profiles, migrations, and tests |
| `sample-data/` | Synthetic business documents |
| `scripts/` | Local setup, smoke tests, and release utilities |
| `docs/` | Architecture, verification, security, and deployment |

## Future Enhancements

Expand retrieval across larger corpora, benchmark citation quality, and verify worker recovery, provider behavior, and browser security on hosted infrastructure. [Engineering roadmap](docs/NEXT_STEPS.md)

## Author

[Harshini](https://github.com/Harshini-003) · Project design, implementation, and verification.
