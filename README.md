# SourceWise — AI Procurement Analyst

[![CI](https://github.com/shubhrara/sourcewise/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/shubhrara/sourcewise/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Live demo: <https://sourcewise-zm5l.onrender.com>**

> Running on Render's free tier — the first request after 15 minutes idle takes
> roughly 30–60 s while the instance wakes.

**The problem:** comparing suppliers, quotes and risks by hand is slow, and it is hard
to explain later why one supplier won.<br>
**What SourceWise does:** it turns supplier, RFQ, risk and negotiation data into
scorecards, rankings, risk ratings and an award recommendation.<br>
**The key design idea:** AI agents choose which tool to run, but plain Python does the
scoring. If the AI fails, the same Python still runs, and `_meta.execution_path` in
every structured response says which path produced the result.

Built with **Google ADK** agents, an **MCP** catalogue server, **Agent Skills**, a
FastAPI service and a React front end.

![Risk assessment page showing the lowest and highest risk supplier, a ranking and a heatmap](docs/images/risk-assessment.png)

---

## What it actually does

| Workflow | Input | Output |
| --- | --- | --- |
| Supplier Evaluation | One supplier record | Capability profile + weighted scorecard, risk flags, tier |
| Supplier Comparison | 2+ supplier records | Ranked scorecards, dimension matrix, tie-breaks |
| RFQ Evaluation | RFQ + supplier quotes | Compliance audit, commercial/technical/delivery scoring, ranking |
| Risk Assessment | One or more suppliers | Ten risk dimensions, severities, heat map, mitigations |
| Negotiation Strategy | Supplier pricing + leverage facts | Kraljic quadrant, BATNA, target/stretch/walk-away prices, concession plan |
| Procurement Recommendation | Consolidated supplier summaries | Award decision, approval route, Markdown report |

Plus a free-text homepage chat where the orchestrator routes the request itself.

---

## Architecture

```mermaid
flowchart TD
    UI["React SPA<br/>frontend_v2"] -->|REST| API["FastAPI<br/>backend/main.py"]

    API --> RUN["llm_runner<br/>single execution path"]

    RUN -->|"ADK orchestration"| ORCH["SourceWise_Orchestrator<br/>LlmAgent"]
    ORCH -->|transfer_to_agent| SPEC["5 specialist agents"]

    SPEC --> SKILL["Agent Skills<br/>SKILL.md + scripts/"]
    SPEC -->|MCPToolset over stdio| MCP["FastMCP server<br/>mcp_server/"]

    MCP --> DB[("SQLite<br/>data/sourcewise.db")]
    MCP --> FS["data/supplier_profiles<br/>data/rfq_templates"]

    RUN -->|deterministic path| DET["Skill engines<br/>(same Python functions)"]
    API --> REPO[("evaluation_runs<br/>persistence")]

    style ORCH fill:#e8f0fe
    style MCP fill:#e6f4ea
    style DET fill:#fef7e0
```

### Two execution paths, never conflated

Every structured response carries `_meta.execution_path`:

| Value | Meaning |
| --- | --- |
| `adk` | The ADK orchestrator delegated to a specialist whose **tool** produced the returned payload. |
| `deterministic` | The orchestrator finished without invoking its analysis tool; the deterministic skill engine produced the payload. |
| `deterministic_error` | The orchestrator raised (quota, timeout); the skill engine produced the payload. `_meta.llm_error` says why. |

### What the AI adds, and how it is checked

The Python engines produce every number. The model has two jobs: it chooses the
specialist and tool, and for risk assessments and award recommendations it writes a
short `ai_summary` explaining the result. Two checks keep it honest:

- **Argument check.** The data the model passes to the tool must equal the data the
  user submitted. If not, the result is thrown away, the Python engine runs on the
  real data, and `_meta.llm_error` is `args_changed`.
- **Number check.** Every number in `ai_summary` must appear in the facts taken from
  the result. If one does not, the summary is removed (`ai_summary: null`). A wrong
  claim written without digits would not be caught, so the UI labels the text as
  AI-written.

Measured results are in [`EVALS.md`](EVALS.md).

The specialist tool and the fallback are **the same Python functions**, so both paths
return identical structures — but which one ran is always reported to the client and
rendered in the UI. The system does not present fallback output as AI orchestration.

---

### Design decisions

| Decision | Why |
| --- | --- |
| One orchestrator plus 5 specialist agents | Each specialist sees only its own prompt, tools and skills, so it has fewer ways to pick the wrong tool. |
| A deterministic fallback | Free model quotas run out. The structured workflows still return a full result, labelled as fallback. |
| SQLite on the free plan | It needs no second service and costs nothing. The catalogue is rebuilt from the CSVs on every boot; run history is lost on restart. |
| `/api/chat` returns `503` when the model fails | There is no Python engine for free text, and an honest error is better than an invented answer. |

---

## Stack

- **Agents** — Google ADK 2.3.0 (`LlmAgent`, `Runner`, `transfer_to_agent`), `gemini-2.5-flash`
- **Tools** — FastMCP 1.28 over stdio, 8 read-only catalogue tools
- **Backend** — FastAPI, Pydantic v2, SQLite
- **Frontend** — React 19, Vite 6, TypeScript, Tailwind, shadcn-style primitives
- **Tests** — pytest, including a real stdio MCP session, both execution paths, and document extraction

---

## Quick start

### 1. Backend

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # then set GEMINI_API_KEY
python backend/init_db.py          # seeds 60 suppliers / 193 products (first run only)
python scripts/seed_mcp_data.py    # optional: rebuilds the committed MCP markdown files

python -m uvicorn backend.main:app --reload --port 8000
```

API docs: <http://localhost:8000/docs>

`python backend/init_db.py` creates and seeds the database from `data/*.csv`. The
database file is not in git, so run this once on a fresh clone. The MCP markdown files
(`data/supplier_profiles/`, `data/rfq_templates/`) are committed, so
`seed_mcp_data.py` is only needed to rebuild them. Both scripts are safe to re-run.

### 2. Frontend

```bash
cd frontend_v2
npm ci             # installs the exact versions in package-lock.json
npm run dev        # http://localhost:5173
```

Set `VITE_API_BASE_URL` in `frontend_v2/.env` if the API is not on `localhost:8000`.

---

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `SOURCEWISE_PROVIDER` | `gemini` | `gemini` or `groq`. Chooses which provider serves every agent. |
| `GEMINI_API_KEY` | – | Required when the provider is `gemini`. `GOOGLE_API_KEY` is accepted and mirrored. |
| `GROQ_API_KEY` | – | Required when the provider is `groq`. Backend-only. |
| `SOURCEWISE_MODEL` | provider default | Model id written the way its provider writes it: `gemini-2.5-flash` or `openai/gpt-oss-120b`. |
| `SOURCEWISE_GROQ_TPM` / `_RPM` | `8000` / `30` | Groq free-tier pacing; the throttle spaces calls to fit the window. |
| `SOURCEWISE_LLM_ENABLED` | `true` | `false` runs purely on deterministic engines — useful for demos. Leave it unset when running the tests: they use fake model replies, and `false` makes 27 of them fail. |
| `SOURCEWISE_LLM_MAX_ATTEMPTS` | `2` | Attempts before falling back after a provider error. |
| `SOURCEWISE_LLM_BACKOFF_SECONDS` | `6` | Linear backoff between attempts. |
| `SOURCEWISE_LLM_TIMEOUT_SECONDS` | `180` | Hard cap on a single ADK run. |
| `SOURCEWISE_AI_SUMMARY_TIMEOUT_SECONDS` | `75` | Time limit for the AI-written summary. After it, the result is returned without one. |
| `SOURCEWISE_CORS_ORIGINS` | localhost:5173 / 4173 | Comma-separated allowed origins. |
| `SOURCEWISE_HISTORY_LIMIT` | `50` | Default history page size. |
| `PORT` | `8000` | API port. |
| `SOURCEWISE_HOST` | `127.0.0.1` | Bind address. Loopback by default; the server warns if you bind wider without a key. |
| `SOURCEWISE_API_KEY` | *(empty)* | Optional shared secret. When set, every `/api` route except `/api/health` requires `X-API-Key`. |

> **Quota note (measured, not assumed).** The Gemini free tier allows **5 requests
> per minute and only 20 requests per day** for a given model. A single multi-agent
> run needs 2–5 sequential calls, so one demo session can exhaust the *daily*
> allowance — after which every run reports `RESOURCE_EXHAUSTED` with a retry time
> roughly 22 hours out. That is expected behaviour, reported honestly in `_meta`, not
> a failure. Either raise the quota or set `SOURCEWISE_LLM_ENABLED=false` for a fully
> deterministic demo; the deterministic path is what the free key can always sustain.

---

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/supplier-evaluation` | Profile + score one supplier |
| `POST` | `/api/supplier-comparison` | Rank multiple suppliers |
| `POST` | `/api/rfq-analysis` | Compare quotes against an RFQ |
| `POST` | `/api/risk-assessment` | Assess and rank supplier risk |
| `POST` | `/api/negotiation-strategy` | Build a negotiation plan |
| `POST` | `/api/procurement-recommendation` | Consolidated award recommendation |
| `POST` | `/api/catalogue-lookup` | Answer a catalogue question through an agent calling an MCP tool |
| `POST` | `/api/chat` | Free-text orchestrator entry point |
| `POST` | `/api/extract-document` | Extract and interpret a supplier/RFQ/quote/proposal PDF or CSV (multipart) |
| `GET` | `/api/demo-datasets` | List curated JSON datasets |
| `GET` | `/api/demo-datasets/{name}` | Fetch one dataset |
| `GET` | `/api/history` | Recent persisted runs |
| `GET` | `/api/history/{run_id}` | Full request + result for a run |
| `GET` | `/api/health` | Status and execution-path counters |

Every structured response is the workflow payload plus `_meta`:

```json
{
  "profile": { "...": "..." },
  "scorecard": { "...": "..." },
  "_meta": {
    "execution_path": "adk",
    "agent_path": ["SourceWise_Orchestrator", "Supplier_Agent"],
    "llm_attempts": 1,
    "llm_error": null,
    "duration_ms": 17453,
    "run_id": "run-8f2c...",
    "tool_calls": [
      { "agent": "SourceWise_Orchestrator", "tool": "transfer_to_agent", "args": { "agent_name": "Supplier_Agent" } },
      { "agent": "Supplier_Agent", "tool": "run_combined_supplier_evaluation", "args": { "supplier_data": { "supplier_id": "SUP-001" } } }
    ]
  }
}
```

`tool_calls` exists so that "the agent did not call its tool" is diagnosable: a run
that called the **wrong** tool now reports `Tools it did call: run_risk_assessment`
instead of looking identical to a run that called nothing.


---

## MCP server

`mcp_server/` exposes a read-only catalogue over stdio. Run it standalone:

```bash
python -m mcp_server.server
```

Tools: `search_suppliers`, `search_suppliers_for_procurement`, `get_supplier`,
`get_supplier_products`, `get_supplier_certifications`, `get_supplier_profile`,
`get_supplier_procurement_inputs`, `load_rfq_template`.

The **Supplier Agent** attaches this server via ADK `MCPToolset` over stdio, filtered to
the six read-only catalogue tools. `mcp_server/mapping.py` translates catalogue rows
(company/rating/trust score/products) into the SourceWise supplier model, tagging every
derived field in a `source` block so modelled values are never mistaken for reported
metrics.

---

## Agent Skills

`skills/` holds seven skills, each with `SKILL.md` (YAML frontmatter + instructions),
`references/`, `assets/` and a working `scripts/` engine:

| Skill | Lines in `scripts/` (`wc -l skills/*/scripts/*.py`) |
| --- | --- |
| `supplier_profile_skill` | 1,913 |
| `rfq_analysis_skill` | 640 |
| `risk_assessment_skill` | 993 |
| `supplier_scoring_skill` | 514 |
| `negotiation_strategy_skill` | 629 |
| `procurement_report_skill` | 622 |
| `utils_skill` | 6 |

Loading is progressive: `utils/skill_loader.py` injects only name + description into the
agent instruction, and the agent calls `read_skill_instruction` / `read_skill_reference`
on demand. Each agent declares an allow-list; out-of-scope reads are refused.

---

## Tests

```bash
pip install -r requirements.txt -r requirements-dev.txt
python backend/init_db.py              # the MCP tests read the seeded database
python scripts/generate_test_data.py   # sample PDFs/CSVs for the document tests
pytest -q
```

Coverage is 80% of `backend/`, `skills/` and `agents/`
(`pytest -q --cov=backend --cov=skills --cov=agents`). GitHub Actions runs the lint
(`ruff check .`), these tests, the front end build and a secret scan on every pull
request: see [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

No API key or network is needed: model replies are faked in the tests. If you skip
`generate_test_data.py`, the document tests are skipped. To count the tests, run
`pytest --collect-only -q`. The latest recorded results are in
[`docs/verification/RESULTS.md`](docs/verification/RESULTS.md).

The tests cover: the five skill engines, the catalogue mapping bridge, every API
endpoint and its validation and provenance metadata, persistence, quota/error handling,
CORS scoping, API-key gating, document extraction (text-layer PDFs, CSV, corrupted and
scanned PDFs rejected with explicit messages), a **real stdio MCP session** that calls all
eight tools, and integration tests that run **both** modes — ADK (tool payload returned
verbatim, provenance recorded) and deterministic/degraded — for all six workflows.

```bash
npm run build       # frontend type-check + production build
```

## Documents

The supplier, RFQ and proposal upload cards accept JSON/CSV **and text-layer PDFs**.
A PDF is sent to `POST /api/extract-document`, read with `pypdf`, and interpreted into
the same records the workflow expects; the UI shows what was extracted (parser, page
count, character count) before the workflow runs. Extraction is deliberately separate
from execution so a bad document never costs a model call.

| Document | Accepted | Notes |
| --- | --- | --- |
| Supplier profile PDF | yes | `Key: Value` lines |
| RFQ PDF | yes | `Key: Value` lines |
| Quotation PDF (multi-quote) | yes | `#COLUMNS:` header + `Quote:` rows |
| Proposal PDF | yes | header block + `Supplier:` rows |
| CSV | yes | header row + first data row per supplier; list cells split on `;`, `,` or `|` |
| Scanned / image-only PDF | no | rejected with "OCR is not implemented" (no OCR in this build) |
| Corrupted PDF | no | rejected with `PdfReadError`, surfaced as an error toast |

Risk Assessment and Negotiation Strategy take numeric matrices rather than documents;
they remain JSON-only by design.

## Deployment

**Live:** <https://sourcewise-zm5l.onrender.com> — branch `main` of this repository,
hosted on Render's **free** plan.

- **One service, one origin.** FastAPI serves `/api/*` and the built React bundle at
  `/` from the same service, so there is no CORS rule and no build-time API URL.
- **Groq is the configured LLM provider.** `render.yaml` sets
  `SOURCEWISE_PROVIDER=groq` with `SOURCEWISE_MODEL=openai/gpt-oss-120b`. The key is
  entered once in the Render dashboard as `GROQ_API_KEY` (`sync: false`); it is never
  in the repository and never reaches the browser.
- **Cold starts.** The free instance sleeps after 15 minutes without traffic, so the
  next request waits roughly 30–60 s while it wakes.
- **Ephemeral SQLite history.** There is no disk and no database add-on.
  `data/sourcewise.db` is recreated and seeded from the committed CSVs on every boot,
  so the 60-supplier catalogue is always available, while evaluation history and
  uploads reset whenever the instance sleeps, restarts or redeploys.

| File | Role |
| --- | --- |
| `render.yaml` | Blueprint: free plan, `singapore`, branch `main`, no disk, health check, Groq settings, `GROQ_API_KEY` as a dashboard secret |
| `scripts/render_build.sh` | Python deps + `npm ci --include=dev && npm run build` |
| `scripts/render_start.sh` | `backend/init_db.py` (creates + seeds), then `uvicorn` on `$PORT` |

To deploy: Render → **New** → **Blueprint** → this repository → **Apply**, and paste
`GROQ_API_KEY` when prompted. Keep the instance type on **Free** and add no disk or
add-on. No other setting is manual — provider, model, Groq pacing and the seeded
catalogue all come from `render.yaml` and the committed CSVs.

Full rationale, verification steps and deployment-specific limitations:
[`docs/deployment.md`](docs/deployment.md).

## Verification & evidence

The latest results are in [`docs/verification/RESULTS.md`](docs/verification/RESULTS.md).
These commands reproduce them. They write their output to `artifacts/`, which is not
in git.

```bash
# 1. Regenerate the synthetic fixtures (safe to re-run; never touches
#    data/sourcewise.db or evaluation_runs)
python scripts/generate_test_data.py   # add --reset to delete them again

# 2. Automated suite with machine-readable results
python -m pytest tests/ -q --junitxml=artifacts/verification/test_reports/pytest_junit.xml

# 3. Live API sweep against a running backend (deterministic mode is enough)
SOURCEWISE_LLM_ENABLED=false python -m uvicorn backend.main:app --port 8000 &
python scripts/verify_live_api.py http://127.0.0.1:8000/api

# 4. Evaluations: the offline one is free, the live one uses model quota
python -m evals.run_offline
SOURCEWISE_LLM_MAX_ATTEMPTS=1 python -m uvicorn backend.main:app --port 8000 &
python -m evals.run_live

# 5. Event-level agent trace for a single workflow
python scripts/diagnose_orchestration.py risk|negotiation|recommendation|mcp

# 6. Frontend
cd frontend_v2 && npm run build
```

---

## Repository layout

```
agents/          Orchestrator + 5 specialist ADK agents
backend/         FastAPI app, config, llm_runner, repository, demo datasets
mcp_server/      FastMCP server, DB/FS services, catalogue mapping
skills/          7 Agent Skills with working engines
prompts/agents/  Versioned system prompts
frontend_v2/     React SPA (current UI)
data/            JSON datasets, catalogue CSVs, MCP markdown artefacts (SQLite file is generated)
tests/           pytest suite
evals/           30 hand-worked cases, offline and live evaluation scripts
scripts/         Data generators, verification scripts, Render build/start scripts
docs/            Architecture and deployment notes
render.yaml      Render blueprint (single free service, no disk)
```

---

## Known limitations

- **Session state is in-memory.** `InMemorySessionService` does not survive a restart;
  conversation continuity across requests is not implemented.
- **`/api/chat` has no deterministic equivalent**, so an LLM failure returns `503`
  rather than fabricated prose. Structured workflows degrade instead.
- **Authentication is optional and minimal by design.** There are no user accounts;
  the API binds to loopback and does not authenticate unless `SOURCEWISE_API_KEY` is
  set, at which point a single shared secret gates every `/api` route. That is
  proportionate for a single-tenant analyst tool and is stated explicitly rather than
  dressed up as a user system.
- **Free-tier quota** limits how often the ADK path can complete; see the note above.
  The daily cap (20 requests) is the binding constraint: a six-workflow sweep will
  report `adk` once and `deterministic_error` for the rest. `scripts/verify_live_api.py
  --paced 22` spaces workflows to respect the per-minute limit, but cannot work around
  an exhausted daily budget.
- **PDF support requires a text layer.** Scanned/image-only PDFs are rejected with an
explicit message because OCR is not implemented; the upload UI reports the reason
instead of silently producing an empty record.
- **Session state is not shared across requests**, so a multi-agent pipeline
  (RFQ → Risk → Negotiation → Recommendation) is specified in the orchestrator prompt
  but is not demonstrated end-to-end; each workflow is verified independently.

## License

[MIT](LICENSE)
