# SourceWise — Demo Script

A short, honest walkthrough that shows what the application actually does. Every
step below was executed against the running system; the expected outputs are the
real payload shapes, not illustrations.

**Setup (once):**

```bash
# Terminal 1
.venv/Scripts/activate          # Windows;  source .venv/bin/activate elsewhere
python -m uvicorn backend.main:app --port 8000

# Terminal 2
cd frontend_v2 && npm run dev    # http://localhost:5173
```

**Quota note before you start.** On a free Gemini key the limit is 5 model calls
per minute. A workflow needs 2–3, so consecutive runs will start reporting
`deterministic_error`. That is the system working as designed: it degrades to the
deterministic engine and *says so*. If you want an uninterrupted demo, export
`SOURCEWISE_LLM_ENABLED=false` and narrate the `_meta` badge — or run each
workflow ~45 s apart to stay inside the limit.

---

## 1. Supplier Evaluation (60 s)

1. Open **Supplier Evaluation**.
2. Choose **Use Demo Dataset**, pick *TechSemi Solutions*.
3. Press **Analyze**.
4. Point out the **provenance banner** above the results:
   - Blue "Served by ADK agent orchestration" with `SourceWise_Orchestrator → Supplier_Agent`
     and the tool-call chips (`run_combined_supplier_evaluation`).
   - Grey "Served by the deterministic skill engine…" when the model was unavailable,
     with the reason printed underneath.

What to say: *"The banner is the honest part. The same Python engine computes the
scorecard either way; `execution_path` tells you whether an agent actually drove it."*

Expected payload: `profile` (scores, labels, reasons, `risks`, certifications,
country/region/industry) and `scorecard` (dimension scores, composite, tier,
strengths/weaknesses).

## 2. Supplier Comparison (60 s)

1. Open **Supplier Comparison** → **Catalogue dataset** → *Compare*.
2. Show the ranked table, the dimension matrix and the tie-breaker note.

Expected: `rankings` (one row per supplier), `comparison_matrix`,
`tie_breaker_applied`.

## 3. RFQ Analysis (60 s)

1. Open **RFQ Evaluation**.
2. Upload `data/rfqs.json` items and `data/quotes.json` entries, or use the demo.
3. Show compliance tiers, commercial/technical/delivery scores and the
   best-commercial / best-technical / best-overall callouts.

Note: uploads are **JSON only**. Accepting `.csv`/`.pdf` and then `JSON.parse`-ing
them used to fail 100% of the time; that affordance is gone.

## 4. Risk Assessment (60 s)

1. Open **Risk Assessment** → **Load Demo Dataset** → **Analyze Risk**.
2. Show the heat map, the per-dimension cards (likelihood/impact/severity/driver)
   and the mitigation list.

Expected: `assessments[]`, `risk_heat_map`, `lowest_risk_supplier`,
`highest_risk_supplier`.

## 5. Negotiation Strategy (60 s)

1. Open **Negotiation Advisor** → **Use Demo Dataset** → *Generate*.
2. Show Kraljic quadrant, BATNA, target/stretch/walk-away, concession plan.
3. Open **Manual Entry** and point out that *every* figure is an input — quoted
   price, benchmark, volume, three scores, market structure, switching cost,
   alternative price, payment terms. Nothing is defaulted behind the user's back.

Expected: `leverage`, `batna`, `objectives` (`target_unit_price`,
`walk_away_price`), `concession_plan`, `recommended_opening_move`.

## 6. Procurement Recommendation (60 s)

1. Open **Procurement Recommendation** → **Use Sourcing Demo** → *Synthesize*.
2. Show the award decision, allocation split, approval route and the rendered
   Markdown report.
3. Open **Manual Report Config** and show the supplier-editor rows: manual mode
   previously reused the demo supplier list and mixed it into the "manual" report.
   Now the report contains only what was typed.

Expected: `recommendation` (`recommended_winner_name`, `award_type`,
`projected_savings_usd`, `approval_actions`), `suppliers[]`, `markdown_content`.

## 7. Persistence (30 s)

1. Open **Dashboard**.
2. "Recent Analyses" lists the runs you just created, newest first, with the
   execution path for each.
3. Open **Settings** — the backend card shows a live `Connected · gemini-2.5-flash`
   plus the persisted-run counts *by execution path* (e.g. `adk: 3`,
   `deterministic_error: 2`). That counter is the honest summary of how much of
   the demo actually ran through the model.

## 8. MCP through an agent (30 s, terminal)

This is the part that cannot be faked by architecture diagrams:

```bash
python scripts/diagnose_orchestration.py mcp
```

Expected real output:

```
CALL  [SourceWise_Orchestrator] transfer_to_agent  args={"agent_name": "Supplier_Agent"}
CALL  [Supplier_Agent] get_supplier  args={"supplier_id": 1}
RESP  [Supplier_Agent] get_supplier  (656 chars, MATCH)
TEXT  [Supplier_Agent] The company name for supplier 1 is Apex Merchandising and its city is Mumbai.
```

That is: the orchestrator routed, the specialist called an **MCP tool over stdio**,
received a 656-character catalogue record, and answered from it.

The same path over HTTP:

```bash
curl -s -X POST http://localhost:8000/api/catalogue-lookup \
  -H 'Content-Type: application/json' \
  -d '{"question":"Who is supplier 1?"}' | python -m json.tool
```

Returns `catalogue_data`, `mcp_calls` (agent + tool + arguments) and `_meta`. If the
agent never reaches the catalogue the endpoint returns **503**, not a fabricated answer.

## 9. Graceful failure (30 s)

```bash
# quota-exhausted / model unavailable: structured workflows degrade and label it
curl -s -X POST http://localhost:8000/api/risk-assessment \
  -H 'Content-Type: application/json' -d '{"suppliers":[]}' -o /dev/null -w '%{http_code}\n'
# -> 422

# free text has no deterministic equivalent, so it fails loudly
curl -s -X POST http://localhost:8000/api/chat \
  -H 'Content-Type: application/json' -d '{"prompt":"  "}' -o /dev/null -w '%{http_code}\n'
# -> 422 (blank prompts are rejected before any model call)
```

---

## One-command smoke test

```bash
python scripts/verify_live_api.py http://127.0.0.1:8011/api      # deterministic instance
python scripts/verify_live_api.py http://127.0.0.1:8000/api --paced 45   # ADK instance, quota-safe
```

The deterministic run is expected to report **12/12 checks passed**. The paced ADK
run reports the real `execution_path` for each workflow.
