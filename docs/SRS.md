# Software requirements specification

AUREON AI helps staff turn business records into evidence-backed management reports. Administrators manage membership, business and research analysts upload and investigate records, reviewers approve or reject drafts, and executives read approved outputs.

An analyst can register, create a workspace, add documents, search evidence, and request analysis. A reviewer can inspect source excerpts and decide whether to approve publication. An executive can download the approved PDF. Audit entries associate actions with an actor and workspace.

Acceptance requires persisted, isolated records, rejection of unauthorized requests, source-linked findings, and successful PDF download after approval. Users must be able to operate the interface with a keyboard and at mobile widths. Long tasks need bounded processing and recoverable state. The development profile targets a Windows laptop with a 16 GB memory budget.

Use synthetic data. Treat retrieved text as untrusted. Live providers receive selected excerpts. Key risks are unsupported findings, malicious input, unavailable providers, and stalled workers. Mitigate with citation checks, bounded inputs, explicit failures, and recorded review.

Milestones proceed from requirements through frontend, persistence/auth, ingestion, orchestration, integration, verification, and deployment preparation.

## Stakeholders and acceptance scenarios

| Persona | Need | Acceptance scenario |
| --- | --- | --- |
| Workspace administrator | Control who can access business records | Register, create a workspace, grant a role to a registered account, and see the action in audit history. |
| Business analyst | Turn operational evidence into a draft | Upload a supported document, see it indexed, and request an analysis against selected sources. |
| Research analyst | Locate relevant passages | Search the workspace and open a preview containing the relevant page and excerpt. |
| Reviewer | Make a recorded decision on someone else's work | Open the draft, inspect citations, and approve or reject once. |
| Executive viewer | Receive an approved assessment | Read or download the approved PDF without permission to create or approve a workflow. |

## Functional requirements

1. Scope document, workflow, approval, and report data to authorized workspace membership.
2. Accept PDF, DOCX, UTF-8 TXT, and CSV uploads. Show validation, processing, and indexing outcomes.
3. Retrieve relevant excerpts with document, page, and chunk identifiers.
4. Execute a bounded six-stage workflow. Expose the actual stage history and AI provider mode.
5. Validate quoted citations against retrieved excerpts. Identify evidence gaps and preserve reviewable source snapshots.
6. Gate PDF generation on a distinct human review decision. Audit uploads, workflow execution, decisions, and downloads.
7. Derive dashboard counts from persisted data. Publish API schemas and provide reproducible local setup.

## Non-functional requirements

- **Security and integrity.** Hash credentials, rotate sessions, isolate workspaces, validate uploads, and record review decisions atomically.
- **Performance and scale.** Keep expensive extraction and analysis on workers. Bound request size and search context. Use indexes and paginated queries.
- **Reliability and recovery.** Surface failed tasks with an actionable status. Preserve committed findings and decisions across restarts.
- **Usability and accessibility.** Support phone, tablet, and desktop layouts, clear keyboard focus, labeled controls, reduced motion, and meaningful status text.
- **Maintainability and auditability.** Version schema changes, keep configurable providers, and record verification against synthetic data.

The platform supports analysis and reporting for human decision-makers. Financial execution, lending decisions, and external irreversible actions are outside scope. The demo uses the local Redis, MySQL, and Celery stack on a CPU-only development laptop. An authorized live provider key is required only for live model execution.
