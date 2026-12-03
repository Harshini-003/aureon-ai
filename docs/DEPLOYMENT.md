# Deployment runbook

This is the original production architecture. For the separate free-tier profile, use [Portfolio deployment](PORTFOLIO_DEPLOYMENT.md).

## Local operation

Start Docker Desktop and run `powershell -ExecutionPolicy Bypass -File scripts/start.ps1`. Compose preserves existing volumes, runs Alembic, and exposes the frontend at http://localhost:5173 and Swagger at http://localhost:8000/docs. To test Groq, set `AI_PROVIDER=groq` and `GROQ_API_KEY` in the ignored root `.env`, restart with the startup script, and run `backend/.venv/Scripts/python.exe scripts/verify-live.py`. This submits one synthetic run and verifies all six stages, live token use, source quotes, and the approval gate.

## Staging approval and setup

Confirm accounts, region, visibility, budget, and allowed providers before provisioning. Use synthetic documents in staging. Moving existing private records requires separate approval.

1. **GitHub.** Create an empty **Private** repository in your approved account. Review staged paths and exclude secrets, uploads, dumps, and generated outputs. Push the approved branch. Grant Railway and Vercel GitHub access to this repository only.
2. **MySQL.** In a separate Railway staging project choose **+ New → Database → MySQL**. Confirm MySQL 8.x, a persistent volume at `/var/lib/mysql`, and scheduled backups. Keep public TCP disabled. Use a database-scoped runtime account and a DDL-capable migration account where practical. Verify `max_allowed_packet` exceeds 8 MiB plus overhead.
3. **Redis.** Choose **+ New → Database → Redis**. Keep public TCP disabled. Retain authentication and verify append-only persistence and a mounted volume in the selected template.
4. **ClamAV.** Choose **+ New → Docker Image** and deploy `clamav/clamav:1.5`. Keep port 3310 private. Allow sufficient RAM for loaded signatures and a volume at `/var/lib/clamav` for definitions if needed. Wait for ClamD to finish loading definitions. [ClamAV Docker guidance](https://docs.clamav.net/manual/Installing/Docker.html)
5. **API.** Create an empty service named `api`. Under **Settings → Source**, connect the approved private repository and branch. Set **Root Directory** to `/backend`. Use the Dockerfile's production stage and default start command. Under **Deploy**, set the **Pre-deploy Command** to `alembic upgrade head`, the health check path to `/api/v1/ready`, the health timeout to 120 seconds, and restart on failure. Only this deployment should run migrations. Use dashboard configuration for new services. Under **Networking**, generate an HTTPS domain targeting the injected `PORT`. [Railway configuration guidance](https://docs.railway.com/config-as-code)
6. **Worker.** Create another service using the same repository and root directory. Under **Settings → Deploy**, set the start command to `celery -A app.worker:worker worker --loglevel=WARNING --concurrency=1 --max-tasks-per-child=100`. Keep it private. Start it after the API migration succeeds. Use one replica initially and monitor queue delay, retries, and stale jobs. Enter the listed variables in **Variables** on both services.
7. **Vercel.** Choose **Add New → Project**, import the private repo, select **Vite**, and set **Root Directory** to `frontend`. Use Node 24, install command `npm ci`, build command `npm run build`, and output directory `dist`. Generate a public-only routing manifest, review it and commit it to the approved branch before deploying.

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts/configure-vercel.ps1 -BackendOrigin https://YOUR-API.up.railway.app
   ```

8. **Domain and HTTPS.** In Vercel use **Settings → Domains → Add** for a custom domain, then add the DNS records it displays. Wait for HTTPS and update Railway `APP_ORIGINS` to the final frontend origin. The same-origin rewrite keeps secure cookies within the frontend origin and avoids permissive CORS. Verify forwarded Origin, cookie flags, near-limit uploads, PDF preview and deep links on the actual deployment. Keep API response caching off. [Vercel rewrites](https://vercel.com/docs/routing/rewrites)

| Variable | Railway value |
| --- | --- |
| `APP_ENV` | `production` |
| `DATABASE_URL` | `mysql+pymysql://USER:ENCODED_PASSWORD@PRIVATE_MYSQL_HOST:3306/DATABASE` |
| `REDIS_URL` | Authenticated private Redis URL. URL-encode credentials. |
| `JWT_SECRET` | Random secret containing at least 32 bytes |
| `APP_ORIGINS`, `COOKIE_SECURE` | Exact frontend HTTPS origin, `true` |
| `DOCUMENT_STORAGE` | `mysql` |
| `CLAMAV_HOST`, `CLAMAV_PORT` | Private ClamAV host, `3310` |
| `AI_PROVIDER`, `GROQ_MODEL`, `GROQ_API_KEY` | `groq`, `openai/gpt-oss-20b`, your provider secret |
| `EMBEDDING_MODE` | `lexical` for initial staging. Optional semantic mode requires the CPU build and additional memory. |
| `PUBLIC_REGISTRATION`, `ENABLE_API_DOCS` | Closed by default. Enable registration temporarily in protected staging when creating test accounts. Swagger is opt-in. |

Keep secrets in Railway variables only. Vercel needs no database or provider secret. Production debug mode is off and no accounts are seeded. Use a trusted edge rate limit before opening registration, since reverse proxies can otherwise share the API's anonymous throttle.

## Storage, backup and release gate

- MySQL persists bytes and embeddings, avoiding a shared Railway filesystem between the API and worker. FAISS is derived from committed workspace-filtered data and has no separate index files to recover. Search still uses a bounded in-process index. Test sizing before loading a larger corpus.
- Before migrating existing filesystem uploads, pause writes, back up the MySQL database and local document volume, then run `docker compose exec -T backend python -m app.import_documents`. It copies only missing files, checks SHA-256, and retains the originals. Check counts and re-index older documents before switching modes. Restore only explicitly approved data in hosted staging.
- Run the synthetic logical backup drill with `powershell -ExecutionPolicy Bypass -File scripts/test-backup.ps1`. For production, enable scheduled Railway volume backups and encrypted logical backups. Restore in a separate project, compare hashes, counts and migration revision, and exercise indexing and approved PDF downloads. [Railway backups](https://docs.railway.com/volumes/backups)
- Redis late acknowledgments and visibility timeout, MySQL execution locks, and a persisted attempt cap support worker recovery. Alert on queue depth and stalled runs. Database commit and broker publish remain separate, so stale jobs need intervention. Provider requests can repeat after a process loss.
- Verify two-account review, revision and rejection, role isolation, Groq execution, preview and PDF download, audit, mobile and desktop themes, and recovery and persistence after hosted restarts. Enable production access only after those checks pass.

## Cost estimate

Railway Hobby starts at $5/month and Pro at $20/month, with plan credit applied to usage. At a combined average 4–7 GB RAM and 0.2–0.8 vCPU, this topology would be about **$44–$86/month on Railway** before storage, backups, and egress. Scanner signatures can dominate idle memory. Vercel Hobby is for personal non-commercial use. Pro starts at **$20/month**. Groq lists GPT-OSS 20B at **$0.17 per million input tokens** and **$0.36 per million output tokens**, or about **$0.92 per 1,000 runs** at 2,000 input and 1,600 output tokens each before retries. Set budget alerts and limits before deployment. These are estimates. [Railway plans and rates](https://docs.railway.com/pricing/plans) · [Vercel pricing](https://vercel.com/pricing) · [Hobby limitations](https://vercel.com/docs/plans/hobby) · [Groq model pricing](https://console.groq.com/docs/models)
