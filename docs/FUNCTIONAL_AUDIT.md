# AUREON functional and security audit

## Findings and repairs

| Existing behavior | Root cause | Repair |
| --- | --- | --- |
| Workspace selection reset after refresh. Names and identities were visually close. | Selected workspace lived only in component state. The selector and account controls lacked distinct context. | Persist the selection per account, validate it against current membership, use workspace names in the selector, and label member emails separately. Administrators can see the member directory. |
| Author-administrators saw approval controls for their own work. Analysts could delete any document in the workspace. | The UI checked the review role without checking ownership. The delete endpoint reused the authoring role policy. | Match author and role checks across the UI and API. Only administrators can delete documents. Analysts retain upload, re-index, and workflow authoring. Reviewers can review another user’s work. |
| A rotated or logged-out session could leave a previously issued bearer token usable until expiration. | Access tokens had no session link. | New tokens reference the rotating refresh record and are rejected after session revocation or rotation. Older tokens expire on their existing short TTL. |
| Excerpts could begin or end mid-word and snippets hid file context. | Indexing used fixed character increments and flattened paragraphs before segmentation. | Preserve PDF page and DOCX section context, chunk on sentence and word boundaries, keep a bounded overlap, and show text-format locations without invented page references. Re-index existing sources explicitly to update their chunks. |
| Irrelevant queries could surface lexical hash collisions or incidental matches. | Ranking relied on a low cosine cutoff alone. | Require genuine lexical overlap in lexical mode, rank candidates by score and term coverage, suppress duplicates, and use a higher semantic threshold. The limits and thresholds remain heuristic. |
| Workflow UI showed completion only. Live failures and empty evidence were hard to distinguish. | Runs stored only stage names and a generic error. | Persist started and finished times, elapsed duration, failure messages, and progress. Validate live JSON and quotes, distinguish Demo Mode, and expose bounded safe provider errors. |
| Review was terminal with approve or reject only. | No revision state or lineage existed. The existing decision column was also too short for the new revision state. | Record revision requests with a comment, preserve the original decision and draft, and let the author submit one linked revision per request. Widen the decision column additively. Require independent approval for the new run. |
| Reports and audit were hard to inspect. | The library filtered only the general run page client-side. PDF and audit responses carried minimal metadata. | Filter the library server-side, show source and approval records, preview and download approved PDFs, and record actor, target, time and outcome. Audit filters are server-side and records have no ordinary-user mutation API. |

## Files changed

- API, storage and worker: `backend/app/main.py`, `db.py`, `security.py`, `documents.py`, `workflow.py`, `worker.py`, and new `pdf.py`.
- Additive schema: `backend/migrations/versions/0002_workflow_audit.py` and `0003_review_decision_width.py`. Existing run, decision, audit, and evidence records are retained. Historical rows can have unavailable telemetry and audit target metadata.
- Browser: `frontend/src/api.ts`, `workspace.tsx`, and `style.css`. The stack, original brand, both themes, and graph remain in place.
- Verification: `backend/tests/test_core.py`, `backend/tests/test_mysql_flow.py`, and `frontend/e2e/workflow.spec.ts`. See [test report](TEST_REPORT.md) for execution results.

## Local operation

In PowerShell at the repository root, start Docker Desktop, then run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

The application opens at `http://localhost:5173` and backend Swagger at `http://localhost:8000/docs`. Optional host development dependencies install with `powershell -ExecutionPolicy Bypass -File scripts/install.ps1`.

```powershell
Push-Location backend
$env:AUREON_INTEGRATION_URL = 'http://localhost:8000/api/v1'
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
Pop-Location

Push-Location frontend
npm.cmd run lint
npm.cmd test
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd run e2e
Pop-Location

docker compose exec -T backend alembic current
docker compose exec -T backend alembic check
```

Use separate browser profiles for an administrator/author and reviewer. Add the reviewer from Workspace settings, upload a synthetic source from `sample-data`, wait for indexing, then submit a workflow. Open it as the reviewer, enter a comment to reject or request revision, or approve it. After a revision request, return to the original run as its author and submit the revised objective. Approve the new run from the reviewer profile and use the Reports library to preview or download it.

## Live AI configuration

Set exactly one provider in the ignored root `.env`, then run the startup script to recreate the API and worker with the updated environment.

| Mode | Required variables | Optional model override |
| --- | --- | --- |
| Groq | `AI_PROVIDER=groq`, `GROQ_API_KEY` | `GROQ_MODEL` |
| OpenAI | `AI_PROVIDER=openai`, `OPENAI_API_KEY` | `OPENAI_MODEL` |
| Demo | `AI_PROVIDER=demo` | None |

Use a chat model with JSON object output support. Selected document excerpts are sent to the configured live provider. The application checks citation IDs and verbatim quotations within the retrieved source. Reviewers assess whether those quotes support the generated claims. Provider requests were contract-tested with simulated responses. Live credentials and real provider execution were outside the verified scope. [Groq Chat API](https://console.groq.com/docs/api-reference) · [OpenAI Chat API](https://platform.openai.com/docs/api-reference/chat/create)

## Deployment readiness

The application is suitable for local demos and controlled staging verification. Production release still requires real-provider testing, a recovery exercise for interrupted worker tasks, HTTPS and secure-cookie configuration, access review, malware scanning or stronger parser isolation, encrypted backup and restore validation, per-tenant quotas, and explicit data-retention policies. The audit trail is append-only through the application API. Database administrators still have database-level privileges. Large-library search still builds FAISS in process over a bounded corpus, and official OCR is outside scope. PDF typography is based on the current ReportLab fonts and has limited coverage of some scripts.

