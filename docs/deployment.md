# SourceWise — Deployment

One web service, one public URL. FastAPI serves the API at `/api/*` and the built
React bundle at `/`, so the browser is always same-origin: no CORS rule, no second
target, no build-time API URL to get wrong.

## Why Render, and why a single service

| Option | Why it was not chosen |
| --- | --- |
| Two services (frontend host + API host) | Needs CORS configuration, a build-time `VITE_API_BASE_URL`, and a redeploy of the frontend whenever the backend URL changes. Two things to get right instead of none. |
| Render free plan | The filesystem is ephemeral and the service sleeps. Evaluation history and provenance would be lost on every restart — the one property a demo of *provenance* cannot lose. |
| Managed Postgres (Neon/Supabase) | Would require rewriting `backend/database.py`, `backend/repository.py` and the MCP data layer from `sqlite3` to a network driver. A 1 GB disk costs less than that rewrite. |
| Docker / Redis / Kubernetes | Not needed by anything in the app. A native Python service builds and starts faster. |

Measured constraint that made the plan safe: Render allows HTTP responses up to
**100 minutes**, and a full Groq workflow takes **~120 seconds**, so no proxy timeout
truncates a run.

## What is in the repository

| File | Role |
| --- | --- |
| `render.yaml` | Blueprint: one Python web service, Starter plan, `singapore`, branch `frontend-redesign`, 1 GB disk at `/var/data`, health check `/api/health`, all non-secret environment variables, `GROQ_API_KEY` marked `sync: false`. |
| `scripts/render_build.sh` | `pip install -r requirements.txt`, then `npm install --include=dev` and `npm run build` in `frontend_v2`. |
| `scripts/render_start.sh` | `python backend/init_db.py` (idempotent), then `exec uvicorn backend.main:app --host 0.0.0.0 --port $PORT`. |

Two decisions inside those scripts are deliberate:

- **`npm install`, not `npm ci`.** `frontend_v2/package-lock.json` is gitignored in
  this repository, so a fresh clone has no lockfile and `npm ci` fails by design.
- **`--include=dev`.** `vite` and `typescript` live in `devDependencies`; omitting
  dev packages when `NODE_ENV=production` breaks the build.

## Persistence

`backend/main.py` reads the SQLite file from `SOURCEWISE_DB_PATH` (default
`data/sourcewise.db`). On Render the checkout under `/opt/render/project/src` is
rebuilt on every deploy, so the blueprint sets:

```text
SOURCEWISE_DB_PATH=/var/data/sourcewise.db
```

`/var/data` is the mounted disk. Consequences:

- the catalogue is seeded once, on first boot, and then left alone;
- `evaluation_runs` (history, `agent_path`, `tool_calls`, request and result JSON)
  survives restarts and redeploys;
- `repository.ensure_schema()` applies additive `ALTER TABLE … ADD COLUMN`
  migrations, so a later schema change does not drop rows.

## Deploying

1. Push the deployment commit to `frontend-redesign`.
2. Render Dashboard → **New** → **Blueprint** → select this repository and branch → **Apply**.
3. When prompted for `GROQ_API_KEY`, paste the key. It is stored as a secret on Render
   and never enters the repository or the browser bundle.
4. The plan must stay **Starter** with the 1 GB disk; the free plan has no disk and no
   persistence.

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
curl -s $BASE/api/history                      # run persisted
```

Then open the URL in a browser: the SPA must load, a workflow must return
`execution_path: "adk"` with `run_id`, and the run must appear in History. Restart
the service from the Render dashboard and confirm the run is still listed — that is
the check that proves the disk mount, not the deploy.

## Known limitations of this deployment

- **No user accounts.** The app is single-tenant by design. `SOURCEWISE_API_KEY` is
  intentionally left unset: a shared secret shipped inside a browser bundle is not a
  secret. Anyone with the URL can call the API and spend the Groq quota. Set the key
  and add `VITE_SOURCEWISE_API_KEY` only if the URL is kept private.
- **Groq free tier is 8,000 tokens/minute.** Every workflow is paced to ~120 s.
  Concurrent users share that budget.
- **`InMemorySessionService`** is unchanged, so a multi-specialist pipeline spanning
  several turns still is not demonstrated end-to-end; each workflow is verified alone.
- **Uploads are not persisted.** Only run history and the catalogue live on the disk.
