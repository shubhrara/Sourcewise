"""
verify_adk_suite.py — controlled ADK verification run.

Sends exactly one request per workflow, plus free-text chat and an MCP catalogue
lookup, against a backend started with SOURCEWISE_LLM_ENABLED=true. The free
Gemini tier allows only 20 requests per day per model and the backend retries a
failed model call (SOURCEWISE_LLM_MAX_ATTEMPTS, default 2), so a run is expected
to be launched with:

    SOURCEWISE_LLM_ENABLED=true SOURCEWISE_LLM_MAX_ATTEMPTS=1 \
        python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

Every workflow gets its own request, so each row stands alone. For each one the
script records the observed execution path, agent path, tool calls and run id,
fetches the persisted history record, and writes the raw response body to
``artifacts/verification/api_responses/adk_raw/<workflow>.json``.

Classification is deliberately strict:

    VERIFIED  execution_path == "adk" and no llm_error
    FALLBACK  deterministic response, no quota condition (agent did not act)
    BLOCKED   quota / rate-limit condition observed — stop, do not retry
    FAILED    any other non-2xx response

A deterministic fallback is never counted as an ADK success. A quota condition
stops the run immediately: the remaining workflows are recorded as BLOCKED and no
further model requests are made.

Usage:
    python scripts/verify_adk_suite.py http://127.0.0.1:8000/api
    python scripts/verify_adk_suite.py http://127.0.0.1:8000/api --paced 6
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8000/api")
PACED = 0.0
if "--paced" in sys.argv:
    PACED = float(sys.argv[sys.argv.index("--paced") + 1])
OUT = Path("artifacts/verification/api_responses/adk_suite.json")
if "--out" in sys.argv:
    OUT = Path(sys.argv[sys.argv.index("--out") + 1])
# --only a,b,c restricts the run to named workflows, so an already-verified
# workflow is never re-billed against the daily model quota.
ONLY = None
if "--only" in sys.argv:
    ONLY = {name.strip() for name in sys.argv[sys.argv.index("--only") + 1].split(",") if name.strip()}
RAW_DIR = OUT.parent / "adk_raw"

# Anything shaped like a provider credential must never reach an artefact.
_SECRET_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_\-]{10,}"),
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"(?i)(api[_-]?key\"?\s*[:=]\s*\"?)[^\s\",}]+"),
)


def sanitize(text: str) -> str:
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub("<redacted>", text)
    return text


def request(path: str, payload=None, method: str | None = None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        f"{BASE}{path}",
        data=data,
        method=method or ("POST" if data is not None else "GET"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as response:
            body = response.read().decode()
            return response.status, json.loads(body) if body else None
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode()
        try:
            return exc.code, json.loads(raw)
        except ValueError:
            return exc.code, raw


def dataset(name: str):
    status, body = request(f"/demo-datasets/{name}")
    if status != 200:
        raise SystemExit(f"cannot load dataset '{name}': HTTP {status}")
    return body["data"]


# Only the orchestration outcome is inspected for a quota condition. Scanning the
# whole response would false-positive on ordinary result text (a supplier or a
# risk factor can legitimately mention "quota").
_QUOTA_PATTERNS = (
    "RESOURCE_EXHAUSTED",
    "429",
    "rate limit",
    "quota",
    "GenerateRequestsPerDay",
)


def quota_signal(meta: dict, body) -> str | None:
    candidates = []
    if isinstance(meta, dict):
        for key in ("llm_error", "error", "detail", "message"):
            value = meta.get(key)
            if isinstance(value, str):
                candidates.append(value)
    if isinstance(body, dict) and isinstance(body.get("detail"), str):
        candidates.append(body["detail"])
    if isinstance(body, str):
        candidates.append(body)
    for text in candidates:
        lowered = text.lower()
        if any(pattern.lower() in lowered for pattern in _QUOTA_PATTERNS):
            return sanitize(text)[:600]
    return None


def main() -> int:
    status, health = request("/health")
    if status != 200 or not isinstance(health, dict):
        raise SystemExit(f"backend not reachable: HTTP {status}")
    print(f"=== ADK verification — {BASE} (llm_enabled={health.get('llm_enabled')}) ===\n")
    if not health.get("llm_enabled"):
        raise SystemExit(
            "llm_enabled=false: restart the backend with SOURCEWISE_LLM_ENABLED=true "
            "and SOURCEWISE_LLM_MAX_ATTEMPTS=1 before running this suite."
        )

    suppliers = dataset("suppliers")
    risk_profiles = dataset("risk_profiles")
    rfqs = dataset("rfqs")
    quotes = dataset("quotes")

    single = suppliers[0]
    trio = suppliers[:3]

    consolidated = [
        {
            "supplier_id": s.get("supplier_id"),
            "supplier_name": s.get("supplier_name"),
            "country": s.get("country"),
            "years_in_business": s.get("years_in_business"),
            "annual_revenue_usd": s.get("annual_revenue_usd"),
            "credit_rating": s.get("credit_rating"),
            "scorecard_score": s.get("scores", {}).get("quality", 70.0),
            "scorecard_label": "Acceptable",
            "rfq_unit_price": 42.5,
            "rfq_total_cost": 5_100_000.0,
            "rfq_lead_time_days": 28,
            "rfq_compliance_tier": "Qualified",
            "overall_risk_score": 34.0,
            "overall_risk_rating": "Medium",
            "max_risk_severity": "High",
            "negotiation_target_price": 39.1,
            "negotiation_walk_away": 44.0,
            "net_leverage": "buyer",
            "kraljic_quadrant": "Strategic",
            "strengths": ["Verified capability"],
            "weaknesses": ["Single-country concentration"],
        }
        for s in suppliers[:2]
    ]

    cases = [
        ("supplier-evaluation", "/supplier-evaluation",
         {"supplier_data": single, "category": "critical_components"}),
        ("supplier-comparison", "/supplier-comparison",
         {"suppliers": trio, "category": "critical_components"}),
        ("rfq-analysis", "/rfq-analysis",
         {"rfq_data": rfqs[0], "quotes": quotes[:3]}),
        ("risk-assessment", "/risk-assessment",
         {"suppliers": risk_profiles[:3]}),
        ("negotiation-strategy", "/negotiation-strategy",
         {"negotiation_data": {
             "supplier_id": single.get("supplier_id"),
             "supplier_name": single.get("supplier_name"),
             "quoted_unit_price": 42.5,
             "benchmark_unit_price": 38.0,
             "annual_volume": 120_000,
             "total_contract_value": 5_100_000.0,
             "supplier_score": 81.0,
             "quality_score": 88.0,
             "delivery_score": 92.0,
             "market_structure": "oligopoly",
             "switching_cost_level": "high",
             "has_alternative_supplier": True,
             "alternative_unit_price": 40.1,
             "current_payment_terms_days": 30,
             "target_payment_terms_days": 60,
         }}),
        ("procurement-recommendation", "/procurement-recommendation",
         {"metadata": {"report_id": "PR-ADK-1",
                       "title": "ADK Verification Sourcing",
                       "category": "critical_components"},
          "suppliers": consolidated}),
        ("chat", "/chat",
         {"message": "In one sentence, which supplier has the best on-time delivery record?"}),
        ("catalogue-lookup", "/catalogue-lookup",
         {"question": "Using the supplier catalogue, name one supplier in Taiwan and its industry."}),
    ]

    if ONLY is not None:
        unknown = ONLY - {name for name, _, _ in cases}
        if unknown:
            raise SystemExit(f"unknown workflow(s) in --only: {sorted(unknown)}")
        cases = [case for case in cases if case[0] in ONLY]

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    records = []
    blocked = False

    for workflow, path, payload in cases:
        if PACED:
            time.sleep(PACED)
        started = datetime.now(timezone.utc).isoformat()

        if blocked:
            records.append({
                "workflow": workflow,
                "status": "BLOCKED",
                "reason": "not attempted: an earlier request hit the model quota",
                "started_at": started,
            })
            print(f"  [BLOCKED] {workflow}: not attempted (quota already exhausted)")
            continue

        status, body = request(path, payload, "POST")
        (RAW_DIR / f"{workflow}.json").write_text(
            sanitize(json.dumps(body, indent=2, default=str)), encoding="utf-8"
        )

        meta = body.get("_meta", {}) if isinstance(body, dict) else {}
        execution_path = meta.get("execution_path")
        llm_error = meta.get("llm_error")
        quota = quota_signal(meta, body)

        if quota:
            outcome = "BLOCKED"
            blocked = True
        elif status >= 400:
            outcome = "FAILED"
        elif execution_path == "adk" and not llm_error:
            outcome = "VERIFIED"
        else:
            outcome = "FALLBACK"

        persisted = None
        run_id = meta.get("run_id")
        if run_id:
            h_status, h_body = request(f"/history/{run_id}")
            persisted = bool(h_status == 200 and isinstance(h_body, dict))

        record = {
            "workflow": workflow,
            "path": path,
            "http_status": status,
            "started_at": started,
            "execution_path": execution_path,
            "agent_path": meta.get("agent_path"),
            "tool_calls": meta.get("tool_calls"),
            "run_id": run_id,
            "llm_error": llm_error,
            "quota_signal": quota,
            "persisted": persisted,
            "raw_response": f"adk_raw/{workflow}.json",
            "status": outcome,
        }
        records.append(record)
        print(f"  [{outcome}] {workflow}: HTTP {status}, path={execution_path}, "
              f"agents={meta.get('agent_path')}, tools={len(meta.get('tool_calls') or [])}, "
              f"persisted={persisted}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(
        {"base": BASE, "llm_enabled": health.get("llm_enabled"),
         "generated_at": datetime.now(timezone.utc).isoformat(),
         "records": records}, indent=2), encoding="utf-8")
    print(f"\nWrote {OUT} and raw responses to {RAW_DIR}")

    verified = sum(1 for r in records if r.get("status") == "VERIFIED")
    fallback = sum(1 for r in records if r.get("status") == "FALLBACK")
    blocked_n = sum(1 for r in records if r.get("status") == "BLOCKED")
    failed = sum(1 for r in records if r.get("status") == "FAILED")
    print(f"VERIFIED={verified} FALLBACK={fallback} BLOCKED={blocked_n} FAILED={failed}")
    return 0 if verified == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
