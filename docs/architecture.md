# SourceWise — Architecture Notes

## 1. Layers

```
frontend_v2 (React 19 + Vite)
      │  REST / JSON
backend/main.py (FastAPI)
      │
backend/llm_runner.py ── the only place ADK is executed
      │
agents/ (ADK LlmAgent graph) ── tools ──► skills/*/scripts/*.py
      │                              └──► mcp_server (stdio, MCPToolset)
      │
backend/repository.py ──► data/sourcewise.db (evaluation_runs)
```

The backend has exactly **one** ADK execution path. Before this refactor each of the
five structured endpoints contained its own ~60-line `Runner` loop that scraped events
for a hard-coded tool name and silently substituted deterministic output. That meant
`execution_path` was unknowable and five copies drifted independently.

## 1b. Model providers (Gemini | Groq)

Provider selection is centralised in `backend/config.py` and `backend/llm_models.py`.
Six agents used to hard-code `model="gemini-2.5-flash"`; each now takes
`model=build_agent_model()`, so exactly one place decides what serves inference.

| `SOURCEWISE_PROVIDER` | Credential | ADK model object | Default model |
| --- | --- | --- | --- |
| `gemini` (default) | `GEMINI_API_KEY` (or `GOOGLE_API_KEY`, mirrored) | bare model-id string | `gemini-2.5-flash` |
| `groq` | `GROQ_API_KEY` | `LiteLlm(model="groq/…")` | `openai/gpt-oss-120b` |

Groq is reached through ADK's LiteLLM bridge (`pip install litellm`; the
`google-adk[extensions]` extra also works but pulls in CrewAI and a much larger
tree). `SOURCEWISE_MODEL` holds the provider's own model id, so switching provider
never leaves a model id that belongs to the other one; `/api/health` reports
`provider`, `provider_label` and `provider_ready`.

### Token window

Groq's free tier is 8,000 tokens/minute. One orchestrator turn costs ~5–7k tokens
(system instruction + specialist descriptions + tool declarations + payload), so an
unthrottled multi-turn run takes a 429 on its second call — and retrying the whole
workflow only re-spends the same budget. `ThrottledLiteLlm` wraps the model with a
sliding 60-second window (`SOURCEWISE_GROQ_TPM`, `SOURCEWISE_GROQ_RPM`) that spaces
calls instead of hammering them. Reservations start from a request-size estimate and
are corrected with the provider's reported `prompt_token_count`, so the accounting
converges on what is really billed.

Two failure modes were found and fixed while building it, both worth remembering:

- **Estimating from `contents` alone.** The user message is ~300 tokens; the billed
  request is ~6,400. The window never filled, so it throttled nothing.
- **Retrying into a full window.** A request larger than the whole budget can never
  fit, so it must wait for the window to drain rather than be sent immediately.

Long enforced waits also let pooled keep-alive sockets die, which surfaced as TLS
`bad record mac` / `WinError 10054` instead of an HTTP error. Those are transport
faults, so the wrapper reconnects once — only when the failed request produced no
output — rather than spending a whole workflow attempt on them.

Measured on the free tier: a full three-turn workflow takes ~120 s and returns
`execution_path: adk`.

## 2. Execution model

`run_workflow(prompt, tool_names, fallback, workflow)` in `backend/llm_runner.py`:

1. If `SOURCEWISE_LLM_ENABLED=false` → call `fallback()`, label `deterministic`.
2. Otherwise execute the ADK `Runner`, collecting:
   - `agent_path` from `event.author`
   - the first matching `event.get_function_responses()` payload whose `name` is in
     `tool_names` (exact match — an early `run_supplier_profile` call must not be
     mistaken for `run_supplier_comparison`)
3. On a captured tool result → return it, label `adk`.
4. On a completed run with no tool result → `fallback()`, label `deterministic`.
5. On provider error (429/timeout) → back off and retry up to `llm_max_attempts`,
   then `fallback()`, label `deterministic_error` with a sanitised `llm_error`.

`run_conversation()` is the free-text equivalent and has **no** fallback: there is no
deterministic answer to "what is DDP?", so failure surfaces as `503` with a friendly
message rather than fabricated content.

## 3. Agent graph

`agents/orchestrator_agent.py` builds `SourceWise_Orchestrator` with five `sub_agents`.
Each specialist:

- loads its system prompt from `prompts/agents/*.md`
- receives a **skill catalogue** (name + description only) appended to the instruction
- exposes `read_skill_instruction` / `read_skill_reference`, scoped by `_REQUESTED_SKILLS`
- exposes its `run_*` analysis tools (imported directly from the skill scripts)
- sets `output_key` so outputs land in shared session state
- sets `disallow_transfer_to_peers = True` so routing stays with the orchestrator

The Supplier Agent additionally attaches an `MCPToolset` over stdio, filtered to six
read-only catalogue tools.

### Why prompts mandate tool calls

Instrumentation showed specialists would call `read_skill_instruction` and then answer
in prose, leaving the endpoint with no tool result. Each specialist prompt now contains a
**MANDATORY TOOL EXECUTION** section (with a precedence clause overriding the older
"missing data" guidance) instructing the agent to call its analysis tool as its first
action. Measured effect: supplier-evaluation, supplier-comparison and rfq-analysis moved
from `deterministic` to `adk`.

## 4. Agent Skills

`utils/skill_loader.py` implements progressive disclosure:

1. `build_skill_catalog()` → frontmatter name/description only (cheap, always present)
2. `read_skill_instruction()` → full `SKILL.md` on demand
3. `read_skill_reference()` → `references/*.md` on demand

Access control is a per-agent `_REQUESTED_SKILLS` allow-list enforced inside the tool
wrapper, so a specialist cannot read another specialist's skill.

## 5. MCP

`mcp_server/` is a FastMCP server split into `tools.py` (registration), `db_service.py`
(SQL), `fs_service.py` (markdown), `mapping.py` (catalogue → SourceWise model).

The catalogue and the skills use different vocabularies, so `mapping.py` is the bridge:

| Catalogue | SourceWise | Rule |
| --- | --- | --- |
| `rating` (3.0–5.0) | `defect_rate_pct` | `(5 - rating) * 1.5`, clamped 0.1–6.0 |
| min product `lead_time_days` | `on_time_delivery_pct` | ≤12→96, ≤17→92, ≤24→87, ≤30→82, else 76 |
| `trust_score` | `credit_rating` | banded AA/A+/A/BBB/BB/B/NR |
| certification flags | `certifications[]` | ISO 9001 / GST Verified / Export Licence |

Every translated supplier carries a `source` block listing `catalogue_supplier_id`,
`trust_score`, `derived_fields` and a note that derived values are modelled estimates.
The mapping is proven to be consumable by the skill engines in `tests/test_mapping.py`.

`data/supplier_profiles/*.md` and `data/rfq_templates/*.md` are generated by
`scripts/seed_mcp_data.py`; before that they were empty, so two of the eight MCP tools
could only ever return "not found".

## 6. Data

Two corpora exist deliberately:

- `data/*.json` — curated analytical datasets (20 suppliers, 10 RFQs, 50 quotes, 15
  contracts, 20 risk profiles, supplier history). Served read-only through
  `/api/demo-datasets` so the UI no longer ships its own copies.
- `data/sourcewise.db` — operational catalogue (60 suppliers, 193 products, 60
  certifications) read by the MCP server.

## 7. Persistence

`backend/repository.py` adds `evaluation_runs` (workflow, execution path, agent path,
**tool calls**, duration, request/result JSON). Persistence failures are logged and
swallowed so a broken database degrades to "not saved" rather than a 500.

Provenance is durable. `tool_calls` is stored as JSON next to `agent_path`, and both
`GET /api/history` and `GET /api/history/{run_id}` return it, so a run reviewed later
can show which tool ran and with what arguments — not just that some agent answered.

The column arrived after the first release, so `ensure_schema()` runs additive
migrations: it reads `PRAGMA table_info(evaluation_runs)` and issues
`ALTER TABLE … ADD COLUMN` for anything missing. Existing rows keep every value they
had and read back with `tool_calls: []` rather than failing.
`tests/test_repository.py::test_legacy_database_is_migrated_without_losing_rows`
builds the old schema by hand and asserts exactly that.

## 8. Provenance and diagnostics

`ExecutionMeta` carries `tool_calls` — every function call made during a run, with
agent, tool name and arguments — and the same trace is persisted with the run. This
turns "no tool result" into something you can diagnose:

- `calls=[]` → the model answered in prose without calling anything.
- `calls=[run_risk_assessment]` when `run_risk_comparison` was required → wrong tool
  selected; `llm_error` names it explicitly.

Specialist prompts therefore pin the exact tool per workflow ("call
`run_risk_comparison`, never `run_risk_assessment`") instead of leaving the choice to
the model, because the two return different payload shapes and the API contract
belongs to one of them.

`scripts/diagnose_orchestration.py <scenario>` prints a full event trace (author,
function calls, response sizes, final text) for one orchestration run.

## 9. Catalogue access path

The orchestrator has **no** MCP tools and must not have any. Catalogue questions route
`SourceWise_Orchestrator → Supplier_Agent`, which owns the `MCPToolset`. Two prompt
sections make this work, and both were needed:

- orchestrator: *CATALOGUE LOOKUP ROUTING* — a catalogue question is not a missing-data
  case; delegate and name the exact tool.
- supplier: *CATALOGUE TOOLS (MCP)* — the tools exist, here is when to use them.

Without them the orchestrator answered "I cannot access external databases", which is
true of the orchestrator but wrong about the system.

### Empty catalogue results

Both search tools return an envelope instead of a bare array:

```json
{"matches": [], "match_count": 0, "no_matches": true, "message": "No catalogue suppliers matched those filters. Report that nothing matched; do not name a supplier that was not returned."}
```

A bare `[]` is ambiguous to a model ("the tool is broken" → answer from memory). The
envelope makes the empty case a fact to report. `/api/catalogue-lookup` mirrors it with
its own `match_count` / `no_matches` / `notice` fields, computed from the tool payload by
`_catalogue_records()`, which understands the envelope, a bare list, and a single
supplier dict. The tool payload itself is still returned verbatim in `catalogue_data`.

### Tool schemas are declared, not free-form

A tool parameter typed `dict[str, Any]` renders as
`{"type": "object", "additionalProperties": true}` — no properties, no required list,
no enums. `run_negotiation_strategy` failed twice with `MALFORMED_FUNCTION_CALL` under
that schema, because the model had to synthesise a 15-key object from prose. It now
takes a Pydantic `NegotiationData` model, which expands into a schema with named
properties, a `required` list and enums for `market_structure` / `switching_cost_level`.
Validation failures (a guessed enum, a missing price) now return a field-level tool
error the model can correct instead of an unparseable call.
`tests/test_negotiation_schema.py` asserts the declaration and the validation behaviour
without spending model quota.

## 10. Database bootstrap

A fresh checkout has no `data/sourcewise.db`. `backend/init_db.py` creates the schema
and seeds the 60-supplier catalogue idempotently, backfilling `trust_score`; the
`evaluation_runs` table is created lazily by `repository.ensure_schema()` on first use.
`tests/test_integration.py::test_empty_data_directory_bootstraps_into_a_usable_database`
asserts the whole path against a throwaway directory.

## 11. Known gaps

- `InMemorySessionService` — no cross-request conversation continuity, so an
  orchestrator pipeline spanning several specialists in one prompt is specified but
  not demonstrated end-to-end.
- Gemini's free tier allows **20 requests per day**; Groq's free tier allows 1,000
day but only **8,000 tokens per minute**, which is why the Groq path is throttled
  and every workflow takes ~2 minutes. A paid tier removes the need for pacing.
- Authentication is a single optional shared secret (`SOURCEWISE_API_KEY`), not a user
  system. The API binds to loopback by default and warns if bound wider without a key.
- `frontend/` (Streamlit) remains as a legacy in-process UI.
