"""
verify_live_api.py — drive every workflow against a running backend over HTTP.

This is the end-to-end check the frontend performs, executed outside the browser
so it can be run against any deployment. It exercises all five procurement
workflows plus chat, provenance, persistence and error handling.

It is deliberately strict: any non-2xx (other than the explicitly expected ones)
makes the script exit non-zero, so it can gate a demo.

The free Gemini tier allows 5 requests/minute, and one workflow can need two
model calls, so a full sweep can exhaust the quota before the end. Pass
``--paced N`` to sleep N seconds before each workflow, which keeps every
individual workflow inside the limit.

Usage:
    python scripts/verify_live_api.py http://127.0.0.1:8000/api
    python scripts/verify_live_api.py http://127.0.0.1:8000/api --paced 45
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from typing import Any

_args = [a for a in sys.argv[1:] if not a.startswith("--")]
BASE = _args[0] if _args else "http://127.0.0.1:8000/api"

PACED_SECONDS = 0.0
if "--paced" in sys.argv:
    PACED_SECONDS = float(sys.argv[sys.argv.index("--paced") + 1])


def pace(label: str) -> None:
    if PACED_SECONDS:
        print(f"  … waiting {PACED_SECONDS:.0f}s for quota ({label})")
        time.sleep(PACED_SECONDS)

PASS, FAIL = "PASS", "FAIL"
results: list[tuple[str, str, str]] = []


def request(
    path: str, payload: Any | None = None, method: str | None = None
) -> tuple[int, Any]:
    url = f"{BASE}{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method or ("POST" if data is not None else "GET"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as response:
            body = response.read().decode()
            return response.status, json.loads(body) if body else None
    except urllib.error.HTTPError as exc:
        body = exc.read().decode()
        try:
            return exc.code, json.loads(body)
        except ValueError:
            return exc.code, body


def record(name: str, ok: bool, detail: str) -> None:
    results.append((name, PASS if ok else FAIL, detail))
    print(f"  [{PASS if ok else FAIL}] {name}: {detail}")


def dataset(name: str) -> Any:
    status, body = request(f"/demo-datasets/{name}")
    if status != 200:
        raise SystemExit(f"cannot load dataset '{name}': HTTP {status}")
    return body["data"]


def main() -> int:
    print(f"=== SourceWise live API verification — {BASE} ===\n")

    status, health = request("/health")
    record(
        "health",
        status == 200 and health.get("status") == "ok",
        f"HTTP {status}, model={health.get('model') if isinstance(health, dict) else '?'}",
    )

    suppliers = dataset("suppliers")
    risk_profiles = dataset("risk_profiles")
    rfqs = dataset("rfqs")
    quotes = dataset("quotes")

    single = suppliers[0]
    trio = suppliers[:3]

    # --- 1. Supplier evaluation -------------------------------------------
    pace("supplier-evaluation")
    status, body = request(
        "/supplier-evaluation",
        {"supplier_data": single, "category": "critical_components"},
    )
    ok = (
        status == 200
        and "profile" in body
        and "scorecard" in body
        and body["profile"].get("supplier_name")
        and body["profile"].get("certifications") is not None
        and body["_meta"]["run_id"]
    )
    record(
        "1. supplier-evaluation",
        ok,
        f"HTTP {status}, path={body.get('_meta', {}).get('execution_path')}, "
        f"composite={body.get('scorecard', {}).get('composite_score')}",
    )
    evaluation_run_id = body.get("_meta", {}).get("run_id")

    # --- 2. Supplier comparison -------------------------------------------
    pace("supplier-comparison")
    status, body = request(
        "/supplier-comparison",
        {"suppliers": trio, "category": "critical_components"},
    )
    ok = (
        status == 200
        and len(body.get("rankings", [])) == len(trio)
        and body.get("comparison_matrix")
    )
    record(
        "2. supplier-comparison",
        ok,
        f"HTTP {status}, path={body.get('_meta', {}).get('execution_path')}, "
        f"ranked={len(body.get('rankings', []))}, "
        f"winner={body.get('rankings', [{}])[0].get('supplier_name') if body.get('rankings') else None}",
    )

    # --- 3. RFQ analysis ---------------------------------------------------
    pace("rfq-analysis")
    status, body = request("/rfq-analysis", {"rfq_data": rfqs[0], "quotes": quotes[:3]})
    ok = status == 200 and len(body.get("comparisons", body.get("rankings", []))) > 0
    record(
        "3. rfq-analysis",
        ok,
        f"HTTP {status}, path={body.get('_meta', {}).get('execution_path')}, "
        f"keys={sorted(k for k in body if k != '_meta')[:6]}",
    )

    # --- 4. Risk assessment ------------------------------------------------
    pace("risk-assessment")
    status, body = request("/risk-assessment", {"suppliers": risk_profiles[:3]})
    assessments = body.get("assessments", []) if isinstance(body, dict) else []
    ok = (
        status == 200
        and len(assessments) == 3
        and body.get("lowest_risk_supplier")
        and body.get("risk_heat_map")
    )
    record(
        "4. risk-assessment",
        ok,
        f"HTTP {status}, path={body.get('_meta', {}).get('execution_path')}, "
        f"assessments={len(assessments)}, "
        f"lowest={body.get('lowest_risk_supplier')}, highest={body.get('highest_risk_supplier')}",
    )

    # --- 5. Negotiation strategy ------------------------------------------
    negotiation = {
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
    }
    pace("negotiation-strategy")
    status, body = request("/negotiation-strategy", {"negotiation_data": negotiation})
    ok = (
        status == 200
        and body.get("objectives", {}).get("target_unit_price") is not None
        and body.get("leverage", {}).get("kraljic_quadrant")
    )
    record(
        "5. negotiation-strategy",
        ok,
        f"HTTP {status}, path={body.get('_meta', {}).get('execution_path')}, "
        f"target={body.get('objectives', {}).get('target_unit_price')}, "
        f"quadrant={body.get('leverage', {}).get('kraljic_quadrant')}",
    )

    # --- 6. Procurement recommendation ------------------------------------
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
    pace("procurement-recommendation")
    status, body = request(
        "/procurement-recommendation",
        {
            "metadata": {
                "report_id": "PR-LIVE-1",
                "title": "Live Verification Sourcing",
                "category": "critical_components",
            },
            "suppliers": consolidated,
        },
    )
    ok = (
        status == 200
        and body.get("recommendation", {}).get("recommended_winner_name")
        and body.get("markdown_content")
    )
    record(
        "6. procurement-recommendation",
        ok,
        f"HTTP {status}, path={body.get('_meta', {}).get('execution_path')}, "
        f"winner={body.get('recommendation', {}).get('recommended_winner_name')}, "
        f"markdown={len(body.get('markdown_content') or '')} chars",
    )

    # --- 7. Chat ----------------------------------------------------------
    pace("chat")
    llm_enabled = bool(health.get("llm_enabled", True))
    status, body = request("/chat", {"prompt": "What is the difference between DDP and FOB?"})
    if llm_enabled:
        ok = status == 200 and bool(body.get("response"))
        note = (
            f"answered by {body.get('agent_path')}" if ok else f"HTTP {status}: {body.get('detail')}"
        )
    else:
        # LLM orchestration disabled: a clean, explains-itself 503 is the
        # correct outcome, not a failure.
        ok = status == 503 and "disabled" in str(body.get("detail", "")).lower()
        note = f"HTTP {status} (expected: LLM disabled) — {body.get('detail', '')[:80]}"
    record("7. chat (free text)", ok, note)

    # --- 8. Persistence ---------------------------------------------------
    status, history = request("/history?limit=10")
    runs = history.get("runs", []) if isinstance(history, dict) else []
    workflows = {run["workflow"] for run in runs}
    record(
        "8. history",
        status == 200 and len(runs) >= 5,
        f"HTTP {status}, runs={len(runs)}, workflows={sorted(workflows)}",
    )

    if evaluation_run_id:
        status, detail = request(f"/history/{evaluation_run_id}")
        ok = (
            status == 200
            and detail.get("run_id") == evaluation_run_id
            and "profile" in (detail.get("result") or {})
        )
        record("9. history detail", ok, f"HTTP {status}")

    # --- 10. Error handling ----------------------------------------------
    status, _ = request("/risk-assessment", {"suppliers": []})
    record("10. validation (empty suppliers)", status == 422, f"HTTP {status}")

    status, body = request("/history/run-does-not-exist")
    record("11. unknown run -> 404", status == 404, f"HTTP {status}")

    # --- Summary ----------------------------------------------------------
    failures = [name for name, verdict, _ in results if verdict == FAIL]
    print(f"\n=== {len(results) - len(failures)}/{len(results)} checks passed ===")
    if failures:
        print("FAILED: " + ", ".join(failures))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
