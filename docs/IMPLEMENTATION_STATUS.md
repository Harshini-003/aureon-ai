# Implementation status

Production-readiness work adds a non-root backend image, MySQL-backed document storage, fail-closed scanning, production configuration checks, and bounded worker retry attempts. The migration and MySQL-backed end-to-end workflow were verified locally. Hosted staging, credentialed Groq, and hosted recovery are gated on approval and credentials. See [deployment runbook](DEPLOYMENT.md) and [test results](TEST_REPORT.md).

| Phase | Status | Delivered and outstanding |
| --- | --- | --- |
| 1. Requirements and architecture | IMPLEMENTED | Requirements, SRS, diagrams, data model, API contract, design system, security notes, and continuation plan. |
| 2. Crimson Noir UI | PARTIALLY VERIFIED | Landing, sign-in, registration, responsive workspace, dark/light themes, source search, workflow graph, approvals, reports, audit, and settings. Dedicated Agent Observatory, full administration, and the command palette are pending. |
| 3. Backend and persistence | VERIFIED for the core flow | MySQL 8.4, Alembic, Argon2, JWT, rotating refresh tokens, workspace membership, and role enforcement. User profile editing and password changes are pending. |
| 4. Documents and retrieval | PARTIALLY VERIFIED | PDF, DOCX, TXT, CSV extraction, checksums, Celery ingestion, workspace-scoped FAISS, preview, deletion, and re-indexing. Embeddings are stored in MySQL. FAISS indexes are rebuilt in process for each query. Collection management and large-corpus indexing remain pending. |
| 5. AI workflow | PARTIALLY VERIFIED | The deterministic six-stage LangGraph workflow has run end to end. The live Groq and OpenAI adapters require provider credentials for verification. Citation validation checks that quotes occur in the selected source. AI-assisted verification and configurable execution limits remain pending. Revision requests preserve history and create a separately reviewed run. |
| 6. Enterprise integration | VERIFIED for the core flow | An independent reviewer can approve, reject, or request revision of an evidence-linked assessment. Approved PDF preview and download, audit activity, and dashboard counts are backed by persisted records. Progress uses polling. Streaming events, notifications, and advanced analytics remain pending. |
| 7. QA and security | PARTIALLY VERIFIED | See TEST_REPORT.md for executed checks. Worker-restart fault injection and a full accessibility audit remain pending. |
| 8. Deployment preparation | PARTIALLY VERIFIED | Compose, Windows scripts, GitHub CI configuration, deployment guidance, and synthetic inputs are present. GitHub CI and externally hosted environments have yet to run. |

The implementation stores approved report text and evidence snapshots on workflow runs. Deleting a source removes it from retrieval. Previously approved reports retain their captured excerpts.

The default local setup uses explicitly labeled demo AI and lexical retrieval. For CPU semantic retrieval, build with `INSTALL_SEMANTIC=1`, set `EMBEDDING_MODE=semantic`, and index documents in a workspace created for that configuration. For live model testing, set the selected provider's API key in the ignored local environment file.

See [next implementation steps](NEXT_STEPS.md).
