# System Architecture

The production reference architecture places Vite static assets on Vercel and routes `/api/v1/*` to the Railway API over HTTPS. Railway runs the API and Celery worker as separate services. Both use private MySQL, Redis, and ClamAV connections. Only the API needs public networking. Groq is called by the worker with selected workspace evidence and no action tools.

In hosted storage mode, document metadata and bytes commit together in MySQL. The worker scans a document before parsing it and publishes extracted chunks and vector data transactionally. FAISS is reconstructed from committed, workspace-filtered rows, so a service restart does not require an index volume or cross-service index synchronization. Local filesystem records remain readable and can be copied into MySQL with the checksum-verifying import command. See [Deployment](DEPLOYMENT.md) for topology and recovery steps.

```mermaid
flowchart LR
  UI[React browser] --> API[FastAPI]
  API --> DB[(MySQL)]
  API --> Q[(Redis)]
  Q --> W[Celery worker]
  W --> DB
  W --> G[LangGraph]
  G --> R[FAISS and CPU embeddings]
  G --> P[Selected AI provider]
```

```mermaid
sequenceDiagram
  Analyst->>API: Upload and request analysis
  API->>Worker: Queue ingestion and workflow
  Worker->>API: Persist findings and source excerpts
  Reviewer->>API: Review and approve
  Reviewer->>API: Download approved PDF
```

Orchestrator → Document Intelligence → Research → Analysis → Verification → Report Generation → Human review.
