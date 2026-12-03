# API reference

All application routes start at `/api/v1`. The [local Swagger UI](http://localhost:8000/docs) shows the executable OpenAPI contract. Authenticated requests use the bearer token. Authentication endpoints that set or use a browser cookie require the `X-Aureon-Client: browser` header.

| Operations | Method and path |
| --- | --- |
| Health and readiness | GET `/health`, GET `/ready` |
| Authentication | POST `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout` |
| Current identity | GET `/me` |
| Workspaces and roles | GET or POST `/workspaces`, GET or POST `/workspaces/{workspace_id}/members` (administrator for membership) |
| Dashboard | GET `/workspaces/{workspace_id}/overview` |
| Documents | GET or POST `/workspaces/{workspace_id}/documents` |
| Preview, re-index, delete | GET `/workspaces/{workspace_id}/documents/{document_id}/chunks`, POST `/workspaces/{workspace_id}/documents/{document_id}/reindex`, DELETE `/workspaces/{workspace_id}/documents/{document_id}` |
| Retrieval | POST `/workspaces/{workspace_id}/search` |
| Workflow execution | GET or POST `/workspaces/{workspace_id}/runs`, GET `/workspaces/{workspace_id}/runs/{run_id}` |
| Decision and release | POST `/workspaces/{workspace_id}/runs/{run_id}/decision`, POST `/workspaces/{workspace_id}/runs/{run_id}/revision`, GET `/workspaces/{workspace_id}/runs/{run_id}/pdf` |
| Workspace audit | GET `/workspaces/{workspace_id}/audit` |

Document and run lists accept an offset and return at most 100 records. Uploads and workflow submissions return HTTP 202. Poll the corresponding resource to track backend state. PDF requests return HTTP 409 before approval. Every response includes a request correlation ID in `X-Request-ID`.

The run list accepts a `status` filter for `approved` or `review`. Run details include the stage timeline, review record, and revision links. Rejection and revision requests require a comment. A revision belongs to its original author and enters a fresh review cycle. PDF requests accept `inline=true` for preview. Viewers receive HTTP 404 for unreleased runs and PDFs. Audit accepts an action prefix and a success or failure outcome. Document deletion requires the administrator role.
