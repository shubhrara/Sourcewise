# SourceWise — Deployment

One web service, one public URL, **$0**. FastAPI serves the API at `/api/*` and the
built React bundle at `/`, so the browser is always same-origin: no CORS rule, no
second target, no build-time API URL to get wrong.

## Why Render free, and why a single service

| Option | Why it was not chosen |
| --- | --- |
| Two services (frontend host + API host) | Needs CORS configuration, a build-time `VITE_API_BASE_URL`, and a redeploy of the frontend whenever the backend URL changes. Two things to get right instead of none. |
| Render Starter + disk | Would keep run history across restarts, but costs money. Rejected on budget: the deployment must cost nothing. |
| Managed Postgres (Neon/Supabase) | A managed database is a second account and another paid tier waiting to happen; it would also mean rewriting `backend/database.py`, `backend/repository.py` and the MCP data layer from `sqlite3` to a network driver. |
| Docker / Redis / Kubernetes | Not needed by anything in the app. A native Python service builds and starts faster. |

The cost of $0 is an **ephemeral filesystem**: the instance's disk is wiped when
the service sleeps (after ~15 minutes idle), restarts, or redeploys. See
[Persistence](#persistence) for exactly what that loses.

Measured constraint that made the plan safe: Render allows HTTP responses up to
**100 minutes**, and a full Groq workflow takes **~120 seconds**, so no proxy timeout
truncates a run.

## What is in the repository

| File | Role |
| --- | --- |
| `render.yaml` | Blueprint: one Python web service, **free** plan, `singapore`, branch `main`, no disk, health check `/api/health`, all non-secret environment variables, `GROQ_API_KEY` marked `sync: false`. |
| `scripts/render_build.sh` | `pip install -r requirements.txt`, then `npm ci --include=dev` and `npm run build` in `frontend_v2`. |
| `scripts/render_start.sh` | `python backend/init_db.py` (creates + seeds SQLite), then `exec uvicorn backend.main:app --host 0.0.0.0 --port $PORT`. |

Two decisions inside those scripts are deliberate:

- **`npm ci`, not `npm install`.** `npm ci` installs the exact versions recorded in
  the committed `frontend_v2/package-lock.json`, so every build gets the same packages.
- **`--include=dev`.** `vite` and `typescript` live in `devDependencies`; omitting
  dev packages when `NODE_ENV=production` breaks the build.

## Persistence

`backend/database.py` reads the SQLite file from `SOURCEWISE_DB_PATH`, defaulting to
`data/sourcewise.db` inside the checkout. With no disk the blueprint leaves that
variable unset, so the database is created next to the source that was just built.

Every boot therefore runs:

1. `init_db.py` → `CREATE TABLE IF NOT EXISTS` for `suppliers`, `products` and
   `certifications`, plus the additive `trust_score` column.
2. `seed_from_csv()` → loads the committed `data/*.csv` catalogue with explicit ids
   and `INSERT OR REPLACE`, so it is idempotent: 60 suppliers, 193 products, 60
   certifications.
3. Random generation only fills a shortfall below 60 suppliers, which never happens
   once the CSVs load.

Consequences on the free plan:

- the **catalogue is always present**: it is rebuilt from committed CSV on each boot;
- **run history does not survive** sleep, restart or redeploy — `evaluation_runs`
  (history, `agent_path`, `tool_calls`, request and result JSON) is lost with the
  filesystem. This is accepted for a $0 deployment;
- **uploads are never persisted anyway**: `backend/main.py` reads the file into
  memory (`await file.read()`) and parses it, so no upload touches disk;
- `repository.ensure_schema()` applies additive `ALTER TABLE … ADD COLUMN`
  migrations on first use, so a schema change never drops rows.

## Deploying ($0)

1. `render.yaml` is on `main`; Render deploys that branch.
2. Render Dashboard → **New** → **Blueprint** → select this repository → **Apply**.
3. When prompted for `GROQ_API_KEY`, paste the key. It is stored as a Render
   environment secret and never enters the repository or the browser bundle.
4. Leave the instance type on **Free**. Do not add a disk, database or any other
   add-on — the blueprint contains none, and `plan: free` needs no payment method.

No other setting is manual. The remaining variables come from `render.yaml`:
provider `groq`, model `openai/gpt-oss-120b`, Groq pacing (`3` attempts, `45`s
backoff, `600`s timeout, `8000` TPM, `30` RPM) and a 10 MB upload cap.

## Verifying a deployment

```bash
BASE=https://<service>.onrender.com
curl -s $BASE/api/health                       # provider, provider_label, provider_ready
curl -s -X POST $BASE/api/supplier-evaluation \
  -H 'Content-Type: application/json' \
  -d '{"supplier": {...}}'                     # expect _meta.execution_path: "adk"
curl -s $BASE/api/history                      # run persisted for this instance
```

Then open the URL in a browser: the SPA must load, a workflow must return
`execution_path: "adk"` with `run_id`, and the run must appear in History. On the
free plan history persists only while the instance stays awake — after a sleep the
list is empty again, which is expected, not a defect.

First request after a sleep also pays a cold start (~50 s: process boot, `init_db.py`,
uvicorn) on top of the ~120 s workflow.

## Known limitations of this deployment

- **No durable history.** Free instance = ephemeral disk. Accept it or move to a
  paid disk (not part of this blueprint).
- **Cold starts.** The service sleeps after ~15 minutes without traffic.
- **No user accounts.** The app is single-tenant by design. `SOURCEWISE_API_KEY` is
  intentionally left unset: a shared secret shipped inside a browser bundle is not a
  secret. Anyone with the URL can call the API and spend the Groq quota. Set the key
  and add `VITE_SOURCEWISE_API_KEY` only if the URL is kept private.
- **Groq free tier is 8,000 tokens/minute.** Every workflow is paced to ~120 s.
  Concurrent users share that budget.
- **`InMemorySessionService`** is unchanged, so a multi-specialist pipeline spanning
  several turns still is not demonstrated end-to-end; each workflow is verified alone.
