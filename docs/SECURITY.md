# Security and Governance

The production configuration requires exact HTTPS frontend origins, secure cookies, private Redis, MySQL-backed document bodies, and a configured ClamAV scanner. FastAPI debug mode is off. Swagger and public registration are opt-in in production. The same-origin Vercel rewrite avoids browser cross-origin credential sharing. Dev Compose remains local and retains its filesystem mode by default.

Production uploads remain unavailable for extraction until ClamAV returns a clean verdict. Scanner failure blocks indexing and retries are bounded. Upload byte limits, accepted formats, filename validation, and parser limits still apply. Redis throttles credential requests, uploads, searches, and workflow submissions. Without trusted edge client IP configuration, authentication throttling can apply to an entire proxy address. Configure trusted edge rate limits before opening registration.

The worker sends only the objective and selected evidence to the chosen provider, treats embedded text as untrusted input, and exposes no action tools. Structured output and exact-source quote checks narrow what reaches review. A human reviewer still decides whether the evidence supports the claim and may approve release. Malware scanning reduces risk but cannot prove a file is safe. Worker resource isolation, approved provider data handling, and retention controls still need operational review.

Access tokens are short-lived bearer JWTs held in browser memory. Refresh tokens are stored as hashes and rotated under a database row lock. The browser sends refresh cookies only to the authentication API path. Cookie endpoints require a custom header and check browser origins. Use HTTPS and enable secure cookies when hosting.

Workspace membership gates document, run, search, report, and audit access. A reviewer cannot decide on a report they authored. Approval locks the run and persists one decision. Login and registration use a Redis-backed request limit. PDF content is escaped before rendering. Uploads have restricted formats, generated storage names, size limits, extraction limits, and worker timeouts.

Live providers receive selected excerpts and the analysis objective. The application gives models no external action tools. Citation validation checks that source IDs and quoted excerpts match the retrieved records. Human reviewers assess whether the cited text supports each claim.

The app uses same-origin proxying. Production security work includes stronger gateway quotas, malware scanning and parser isolation, secrets rotation, backup/restore exercises, complete retention controls, and a production access review. Source deletion removes retrieval access. Approved reports keep evidence snapshots for audit consistency. Use synthetic demonstration data.
