# Aureon on free tiers

This is a separate personal-portfolio deployment. The [original production architecture](DEPLOYMENT.md) retains Railway, MySQL, Redis, Celery, and ClamAV. Use a fresh TiDB database and synthetic documents for the public portfolio. Do not copy local records or secrets to it.

## What ₹0 supports

| Service | Select | Limits and billing behavior |
| --- | --- | --- |
| GitHub | GitHub Free | The public repository should contain source code and synthetic examples. Keep secrets, private documents, and database contents out of Git. |
| Vercel | Hobby, personal non-commercial use | Use the supplied subdomain. Keep the account on Hobby. [Vercel Hobby](https://vercel.com/docs/plans/hobby) |
| Render | One Free Docker web service | No persistent disk, shell, or dedicated free worker. Spins down after 15 minutes idle, and the first request can take about a minute. Free workspaces get 750 instance hours/month. Without a payment method, exceeding relevant allowances can suspend service or disable new builds. [Render Free](https://render.com/docs/free) |
| TiDB | MySQL-compatible Cloud Starter, $0 spending limit | Eligible Starter instances include 5 GiB row storage and 50M request units/month. Quota exhaustion can restrict access. Leave spending at $0 and omit a card. [TiDB quotas](https://docs.pingcap.com/tidbcloud/serverless-limitations/) |
| Groq | Free account quota | Use the free key and confirm the model is available under your account limits. Do not upgrade or add a payment method. Provider quotas and rate limits can stop new runs. [Groq limits](https://console.groq.com/docs/rate-limits) |

If a console asks for payment or selects a paid option, stop there. These quotas are independent. This setup targets ₹0 while eligible and within each quota.

## Why the portfolio profile differs

- A single Render API process runs a database-backed job loop. A submission and its job commit together. Claims have three-minute leases; a replacement process resumes expired jobs and fences writes from older claims. Failed database operations retry with backoff, and execution is capped at three claims. Background execution pauses while the web service sleeps and resumes on inbound traffic. There is no scheduled keep-alive, and a crash after sending a Groq request can repeat that inference.
- MySQL-compatible tables hold source bytes, embeddings, quotas, and jobs. FAISS is recreated from authorized rows. Hosted TiDB connections require TLS with certificate and hostname checks and pessimistic transactions. Portfolio jobs use conditional updates and row locks without MySQL advisory locks.
- A full ClamAV scanner does not fit the Free service. Portfolio mode rejects PDF, DOCX, archives, binary data and certain disguised active formats. It only parses bounded printable UTF-8 TXT and CSV as inert text, up to 16 KiB each and 12 documents per workspace. CSV is limited to 500 rows and 32 columns. Raw input is never executed or served as a file. This profile does not perform malware scanning. To use a PDF or Word source, export its synthetic contents to text yourself or use the existing scanned production deployment.
- The site is public. Creating an account requires a private enrollment code. Keep it out of the frontend configuration. Give it to intended reviewers, and share only synthetic reports. A site-wide daily cap of 20 live workflow submissions reduces quota risk.

## 1. Confirm the public source repository

Verify that [Harshini-003/aureon-ai](https://github.com/Harshini-003/aureon-ai) has the audited `main` branch before connecting hosting services. Use Git Credential Manager or browser sign-in as `Harshini-003` when publishing. Push only the prepared publication branch. Keep local-only branches, database dumps, `.env`, and private inputs off the public repository.

## 2. Create a TiDB Cloud Starter database

1. Sign in to TiDB Cloud. In your project choose **Create Instance → Starter → MySQL-compatible**. Confirm the **$0** spending limit. Choose the closest available region to Render Singapore, or select another free region in both services if necessary.
2. Open the instance **Connect** panel. Choose the public endpoint and the MySQL connection settings. Record host, port, and the full prefixed username. Generate a password and create or select a fresh database, for example `aureon_portfolio`. The account must be authorized to apply Alembic migrations and operate this database.
3. Form `mysql+pymysql://FULL_USER:URL_ENCODED_PASSWORD@HOST:4000/aureon_portfolio?charset=utf8mb4`. Put it only in the Render `DATABASE_URL` secret. Confirm TLS requirements and any access-list settings in the Connect panel. If using an IP restriction, allow only the supported Render outbound addresses for the service region. [TiDB instance setup](https://docs.pingcap.com/tidbcloud/create-tidb-cluster-serverless/?plan=starter)

## 3. Reserve the Vercel origin, then configure Render and Groq

1. Sign in to Vercel as `harshinits003-7645` on Hobby. Choose **Add New → Project**, install the GitHub integration for this repository, and import it. Set **Root Directory** to `frontend`, select **Vite**, and use Node 24, build `npm run build`, output `dist`. Add the public build variable `VITE_AUREON_PROFILE=portfolio`. Use the stable project subdomain shown under **Settings → Domains** as the frontend origin. The API becomes usable after the rewrite is deployed.
2. In GroqCloud choose the free account's **API Keys → Create API Key**. Save the value directly to Render's secret field. Do not switch to a billed plan and do not enter it in Vercel or GitHub. Confirm `openai/gpt-oss-20b` in Groq's Models and Limits pages.
3. In Render choose **New → Blueprint**, connect the GitHub repository, and select `main`. Inspect `render.yaml` and confirm exactly one **Free** Docker web service in the chosen region. Leave payment methods unset. Enter `DATABASE_URL`, `APP_ORIGINS` (the exact Vercel HTTPS origin, with no trailing slash), and `GROQ_API_KEY`. Render generates `JWT_SECRET` and `PORTFOLIO_SIGNUP_CODE`. Keep both private. Blueprint sets `APP_ENV=portfolio`, `TIDB_TLS=true`, `COOKIE_SECURE=true`, `DOCUMENT_STORAGE=mysql`, `EMBEDDING_MODE=lexical`, and the Groq settings. API startup applies Alembic before opening the port. Check the log for migration completion. [Render Blueprints](https://render.com/docs/blueprint-spec)
4. Open the Render service's **Settings** and copy the assigned HTTPS `onrender.com` origin. Use it to generate the actual Vercel rewrite from the checked-in portfolio template.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/configure-vercel.ps1 -Portfolio -BackendOrigin https://YOUR-SERVICE.onrender.com
git add frontend/vercel.json
git diff --cached -- frontend/vercel.json
git commit -m "Connect portfolio frontend to Render API"
git push origin HEAD:main
```

If a production `frontend/vercel.json` already exists locally, preserve it on its existing branch before generating a portfolio manifest. The script refuses to overwrite it. Redeploy the Vercel project if its Git deployment did not happen automatically. The rewrite forwards same-origin API requests to Render. Cookies stay Secure, HttpOnly, and SameSite, and the backend permits only the configured browser origin. The backend does not need permissive CORS. No provider secret is a `VITE_*` variable.

## 4. Hosted acceptance

1. Open the Vercel deployment in Chrome. Wait for a cold start if necessary. Verify the same-origin `/api/v1/ready` route returns ready and auth cookies have the secure flags.
2. Register an administrator and a reviewer in separate browser profiles using the enrollment code. Create a workspace, add the reviewer, and upload `sample-data/operational-risk.txt`.
3. Confirm indexing, search for supplier concentration, and submit a risk analysis. Require **LIVE AI · groq**, all six stages, model tokens, a structured finding and matching source quote. Verify the author cannot self-approve or download early.
4. As the reviewer, request a revision. Resubmit as the author and approve the new run as the reviewer. Preview and download the approved PDF. Check the audit history and a workspace isolation denial.
5. Repeat a search after a free-tier sleep or redeploy. Check mobile and desktop themes. If any limit, credential, TLS, migration, or Groq issue blocks these steps, report the specific boundary and keep deployment status unverified.

## Local portfolio test

```powershell
docker compose -f docker-compose.portfolio.yml up --build -d --wait
docker compose -f docker-compose.portfolio.yml exec -T backend alembic current
docker compose -f docker-compose.portfolio.yml exec -T -e AUREON_PORTFOLIO_TEST_DB=true backend python -m pytest -q
$env:AUREON_INTEGRATION_URL = 'http://localhost:8100/api/v1'
Push-Location backend
.\.venv\Scripts\python.exe -m pytest -q
Pop-Location
$env:AUREON_FRONTEND_URL = 'http://localhost:5180'
Push-Location frontend
npm.cmd test
npm.cmd run lint
npm.cmd run build
npm.cmd run e2e
Pop-Location
```

This uses an isolated synthetic TiDB container and ports 8100 and 5180. The normal MySQL stack, ports and volumes remain separate. Local TiDB can exercise storage, SQL, locking, and migrations. Hosted Starter TLS, quotas and the Vercel-to-Render proxy still require authenticated staging tests.
