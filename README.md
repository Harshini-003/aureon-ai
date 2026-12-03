<img src="frontend/public/mark.svg" width="48" alt="AUREON logo">

# AUREON AI

**Enterprise Intelligence & Agentic Workflow Automation Platform**

Intelligence that understands, orchestrates, and delivers.

AUREON turns business documents into source-linked findings, a human review decision, and a downloadable executive assessment. The local edition uses React, strict TypeScript, Vite, FastAPI, MySQL 8.4, Redis, Celery, LangGraph, and FAISS.

## Features

- Workspace-scoped document ingestion, search, and source inspection.
- Six-stage analysis with explicit Demo Mode or live provider selection.
- Independent review, revision, rejection, and approval before PDF export.
- Audit history, role-based access, and responsive Crimson Noir dark and light themes.

## Architecture

```mermaid
flowchart LR
    B["Browser / React + Vite"] --> A["FastAPI"]
    A --> D[("MySQL or TiDB")]
    A --> Q["Celery or portfolio database queue"]
    Q --> W["LangGraph workflow"]
    W --> R["FAISS evidence retrieval"]
    R --> D
    W --> P["Configured AI provider"]
    W --> D
```

The API controls access to source documents, workflows, and reports. The workflow stores evidence and draft findings. The reviewer records a decision before the API releases a PDF.

## Run locally on Windows

With Docker Desktop running, open PowerShell in this repository and run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

- Frontend [localhost:5173](http://localhost:5173)
- Backend health [localhost:8000/api/v1/health](http://localhost:8000/api/v1/health)
- Swagger [localhost:8000/docs](http://localhost:8000/docs)

Compose installs container dependencies and runs the Alembic migration. Optional host development dependencies are installed with `scripts/install.ps1`. Stop services with `scripts/stop.ps1`.

## Run the synthetic demo

1. Register an analyst account and create a workspace. Create a second account for the reviewer in a private browser window or separate browser profile.
2. Open Workspace settings from the analyst account and add the second account as a reviewer. Reload the reviewer’s browser.
3. Upload `sample-data/operational-risk.txt` under Documents. Wait for the ready status.
4. In Knowledge Base, search for “supplier risk” and inspect the returned excerpt.
5. Open Workflow Studio and request “Identify the supplier risk.” Open the run to view its six stages and source excerpts.
6. From the reviewer account, open Approvals, review the evidence, approve the report, and download the PDF. Audit activity records the decision and download.

The starter environment explicitly selects deterministic demo AI and lexical FAISS retrieval. For live analysis, set `AI_PROVIDER=groq` and `GROQ_API_KEY` in the local `.env`. Optional OpenAI uses `AI_PROVIDER=openai` and `OPENAI_API_KEY`. Set `EMBEDDING_MODE=semantic` and `INSTALL_SEMANTIC=1` before building for CPU sentence embeddings. Re-upload documents into a fresh workspace after changing embedding modes and allow the model to download on first use.

To upload all five synthetic files, run `powershell -ExecutionPolicy Bypass -File scripts/seed.ps1 -Email your-local-account@example.com`. The script prompts for your password and skips documents already present in the demo workspace.

## Screenshots

![Crimson Noir landing page](docs/screenshots/landing-1440.png)

![Workspace dashboard](docs/screenshots/dashboard-1440.png)

[Mobile landing page](docs/screenshots/landing-390.png)

## Engineering

For a personal, no-card deployment, use the separate [₹0 portfolio guide](docs/PORTFOLIO_DEPLOYMENT.md). It uses Vercel Hobby, Render Free, MySQL-compatible TiDB Starter, and Groq Free. The local and Railway production profiles remain available.

The [functional audit](docs/FUNCTIONAL_AUDIT.md) documents permissions, revision handling, source indexing, provider configuration, and production readiness.

The [deployment runbook](docs/DEPLOYMENT.md) covers Vercel, Railway, private data services, ClamAV, migrations, backups, HTTPS, and estimated costs. For a local Groq check, set `AI_PROVIDER=groq` and `GROQ_API_KEY` in the ignored root `.env`, run `scripts/start.ps1`, then run `backend/.venv/Scripts/python.exe scripts/verify-live.py`. This sends one synthetic assessment through the real provider and checks all six stages. Demo Mode remains available through `AI_PROVIDER=demo`.

- [Requirements](docs/SRS.md) · [Architecture and agent flow](docs/ARCHITECTURE.md) · [Database model](docs/DATABASE_DESIGN.md)
- [Crimson Noir](docs/DESIGN_SYSTEM.md) · [API](docs/API_REFERENCE.md) · [Security](docs/SECURITY.md)
- [Verification](docs/TEST_REPORT.md) · [Implementation status](docs/IMPLEMENTATION_STATUS.md) · [Deployment](docs/DEPLOYMENT.md)

The repository contains `frontend/`, `backend/`, `docs/`, `scripts/`, and `sample-data/`. Run container unit tests with `scripts/test.ps1`. For integration verification, set `AUREON_INTEGRATION_URL=http://localhost:8000/api/v1` and run `python -m pytest -q` from `backend/` using its virtual environment. From `frontend/`, install Chromium with `npx playwright install chromium`, then run `npm run e2e` against the Compose stack.

## Portfolio deployment limits

Render Free can sleep while idle. The durable database queue resumes after the API wakes. The portfolio accepts bounded UTF-8 TXT and CSV files only. Scanned PDF and DOCX ingestion remains available in the separate production profile. Enrollment is invitation-only and provider quotas can pause new live runs. Use the [portfolio deployment and hosted acceptance guide](docs/PORTFOLIO_DEPLOYMENT.md) before sharing a live URL.
