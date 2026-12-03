# Testing and Quality Assurance

## Hosted Profile Verification in Local TiDB

| Check | Actual result |
| --- | --- |
| Isolated local TiDB 8.5 with a 512 MiB API limit | Alembic migrated to `0005_portfolio_queue` and reported no schema drift. |
| Backend HTTP integration and unit suite | 39 passed and one isolated database fixture skipped, both against TiDB portfolio and the original MySQL stack. |
| TiDB-specific queue tests | 9 passed inside the TiDB-backed API container, including lease fencing, persisted bytes, and database quota counters. |
| Recovery | An expired synthetic lease was reclaimed automatically after the portfolio API restarted. |
| Frontend | 2 Vitest tests, 2 Playwright tests against local TiDB, production build, and ESLint passed. Ruff passed. |
| Hosted security configuration | Separate unit check verified that hosted portfolio startup rejects missing enrollment or verified-TLS settings. |
| Routing | Portfolio Vercel configuration generator produced the API-first rewrite and SPA fallback in an isolated test directory. |

Cloud Starter TLS, Render cold-start response handling through Vercel, live Groq execution, and public end-to-end tests require the actual hosted accounts and endpoints.

## Production-readiness verification

| Check | Actual result |
| --- | --- |
| Python suite against local MySQL and Redis/Celery | 31 passed using MySQL-backed uploads |
| Frontend unit and Playwright suites | 2 Vitest and 2 Chromium end-to-end tests passed |
| Builds and lint | Vite production bundle, Docker production-stage build, Ruff, and ESLint passed |
| Schema | `0004_production_storage` at head, no drift detected |
| Restore | Isolated synthetic MySQL dump restored with matching document SHA-256 |
| Persistence | Synthetic MySQL document and FAISS retrieval verified after API and worker restart |
| Queued job recovery | A document submitted with Celery stopped indexed after the worker restarted |
| Scanner | A real local ClamAV daemon accepted a clean synthetic document using the private INSTREAM connection. Rejection and unavailable-verdict behavior passed unit tests. |
| Secrets | Zero reachable Git commits and zero credential-pattern matching files in the checked source tree. Local secret file ignored. |
| Groq and cloud | No authenticated Groq request or hosted deployment executed. Waiting for secure credentials and hosting approval. |

The final Docker image ran as UID 10001. Hosted HTTPS, proxy behavior, real model execution, hosted backup restoration, and crash recovery during an in-flight provider request still require staging verification.

## Previous functional audit

The audit ran on Windows using Python 3.12, Node 24, Docker Desktop, MySQL 8.4, Redis, Celery, Chromium, and the compiled frontend bundle.

| Check | Baseline | After repairs |
| --- | --- | --- |
| Pytest against MySQL and Celery | 15 passed | 19 passed |
| Vitest | 2 passed | 2 passed |
| Playwright with Chromium | 2 passed | 2 browser tests passed |
| Production frontend build | Existing Compose bundle served | Compiled Compose bundle built and exercised by Chromium |
| Ruff and ESLint | Frontend lint passed | Both passed |
| Alembic | Existing schema retained | `0003_review_decision_width` at head, with no new operations reported by `alembic check` |
| Dependency audits | Prior report archived in repository history of the task | npm reported zero vulnerabilities. pip-audit reported no known vulnerabilities in the installed core Python environment. |
| Semantic ranking | Previously verified on original chunking | Current chunking and CPU MiniLM + FAISS ranked the supplier passage above the unrelated passage, with the supplier result above the configured floor. |

The expanded MySQL check exercised token rotation and revocation, administrator and reviewer membership rules, viewer isolation, upload, retrieval, re-indexing, all six stages, separate reviewer approval, rejection, revision lineage, blocked release, inline PDF preview, PDF text extraction, audit filters, and document deletion. The first expanded run exposed a short decision column. The follow-up migration and final suite verified its repair on the existing local database.

Playwright used separate administrator and reviewer browser contexts. It verified workspace persistence on reload, term highlighting, review and resubmission, approved PDF preview and download, and audit visibility. The visual test covered the landing page at 1440, 1280, and 390 pixels, mobile navigation, light-mode switching, and horizontal overflow. Dark desktop and light mobile screenshots were inspected.

Live provider integration was tested against simulated HTTP responses for both adapters. Live provider calls, worker termination and recovery, large-corpus evaluation, external hosting, and a complete accessibility audit remain unverified.
