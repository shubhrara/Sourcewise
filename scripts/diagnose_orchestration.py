"""
diagnose_orchestration.py — ground-truth trace of one ADK orchestration run.

Prints, for every event emitted by the Runner:

    author, function calls (name + arguments), function responses
    (name + payload size), and any text parts.

This is a diagnostic harness, not a test. It is used to establish *why* a
specialist agent does or does not produce a capturable tool response, instead
of guessing.

Usage:
    ./.venv/Scripts/python.exe scripts/diagnose_orchestration.py risk
    ./.venv/Scripts/python.exe scripts/diagnose_orchestration.py negotiation
    ./.venv/Scripts/python.exe scripts/diagnose_orchestration.py recommendation
    ./.venv/Scripts/python.exe scripts/diagnose_orchestration.py mcp
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv()

from backend.config import ensure_gemini_env, settings

ensure_gemini_env()

SUPPLIERS = [
    {
        "supplier_id": "SUP-001",
        "supplier_name": "Apex Semiconductor Solutions",
        "country": "Taiwan",
        "credit_rating": "A",
        "years_in_business": 18,
        "annual_revenue_usd": 420_000_000.0,
        "on_time_delivery_pct": 96.5,
        "defect_rate_pct": 0.8,
        "capacity_utilisation_pct": 82.0,
        "single_source": True,
        "esg_score": 74.0,
        "regulatory_violations_3y": 0,
    },
    {
        "supplier_id": "SUP-002",
        "supplier_name": "Meridian Components Ltd",
        "country": "Malaysia",
        "credit_rating": "BBB",
        "years_in_business": 9,
        "annual_revenue_usd": 96_000_000.0,
        "on_time_delivery_pct": 91.0,
        "defect_rate_pct": 2.1,
        "capacity_utilisation_pct": 74.0,
        "single_source": False,
        "esg_score": 63.0,
        "regulatory_violations_3y": 1,
    },
]

NEGOTIATION_DATA = {
    "supplier_id": "SUP-001",
    "supplier_name": "Apex Semiconductor Solutions",
    "quoted_unit_price": 42.50,
    "benchmark_unit_price": 38.00,
    "annual_volume": 120_000,
    "total_contract_value": 5_100_000.0,
    "supplier_score": 81.0,
    "quality_score": 88.0,
    "delivery_score": 92.0,
    "market_structure": "oligopoly",
    "switching_cost_level": "high",
    "has_alternative_supplier": True,
    "alternative_unit_price": 40.10,
    "current_payment_terms_days": 30,
    "target_payment_terms_days": 60,
}

PROCUREMENT_METADATA = {
    "report_id": "PR-2026-014",
    "title": "Q3 Semiconductor Components Sourcing",
    "category": "semiconductor_components",
    "created_date": "2026-11-14",
}

PROCUREMENT_SUPPLIERS = [
    {
        "supplier_id": "SUP-001",
        "supplier_name": "Apex Semiconductor Solutions",
        "country": "Taiwan",
        "years_in_business": 18,
        "annual_revenue_usd": 420_000_000.0,
        "credit_rating": "A",
        "scorecard_score": 86.0,
        "scorecard_label": "Preferred",
        "rfq_unit_price": 42.50,
        "rfq_total_cost": 5_100_000.0,
        "rfq_lead_time_days": 28,
        "rfq_compliance_tier": "Fully Compliant",
        "overall_risk_score": 34.0,
        "overall_risk_rating": "Medium",
        "max_risk_severity": "High",
        "negotiation_target_price": 39.10,
        "negotiation_walk_away": 44.00,
        "net_leverage": "buyer",
        "kraljic_quadrant": "Strategic",
        "strengths": ["Qualified dual-fab capacity", "Strong delivery record"],
        "weaknesses": ["Single-country concentration"],
        "procurement_decision": "Conditional Award",
        "approval_route": "Category Manager + VP Supply Chain",
    },
    {
        "supplier_id": "SUP-002",
        "supplier_name": "Meridian Components Ltd",
        "country": "Malaysia",
        "years_in_business": 9,
        "annual_revenue_usd": 96_000_000.0,
        "credit_rating": "BBB",
        "scorecard_score": 72.0,
        "scorecard_label": "Acceptable",
        "rfq_unit_price": 40.10,
        "rfq_total_cost": 4_812_000.0,
        "rfq_lead_time_days": 35,
        "rfq_compliance_tier": "Qualified",
        "overall_risk_score": 41.0,
        "overall_risk_rating": "Medium",
        "max_risk_severity": "High",
        "negotiation_target_price": 37.40,
        "negotiation_walk_away": 41.50,
        "net_leverage": "balanced",
        "kraljic_quadrant": "Leverage",
        "strengths": ["Lower unit price", "Second-source capability"],
        "weaknesses": ["Thinner balance sheet", "Longer lead time"],
        "procurement_decision": "Hold as Second Source",
        "approval_route": "Procurement Manager Approval",
    },
]

PROMPTS = {
    "risk": (
        "Call the run_risk_comparison tool for these suppliers. "
        "Do not answer from your own reasoning.\n\n"
        "Focus: Analyze financial, operational, ESG, and geopolitical risks.\n\n"
        f"Suppliers Data:\n{json.dumps(SUPPLIERS)}"
    ),
    "negotiation": (
        "Call the run_negotiation_strategy tool for this supplier. "
        "Do not answer from your own reasoning.\n\n"
        "Focus: Formulate objectives, tactics, concessions, and Kraljic quadrant.\n\n"
        f"Negotiation Data:\n{json.dumps(NEGOTIATION_DATA)}"
    ),
    "recommendation": (
        "Call the run_procurement_report tool for these supplier summaries. "
        "Do not answer from your own reasoning.\n\n"
        "Focus: Synthesise findings into final award recommendations.\n\n"
        f"Metadata:\n{json.dumps(PROCUREMENT_METADATA)}\n\n"
        f"Suppliers Data:\n{json.dumps(PROCUREMENT_SUPPLIERS)}"
    ),
    "mcp": (
        "Use your MCP catalogue tools to look up supplier 1 in the procurement "
        "database, then report that supplier's company name and city. "
        "You must call a tool; do not answer from memory."
    ),
}

EXPECTED = {
    "risk": "run_risk_comparison",
    "negotiation": "run_negotiation_strategy",
    "recommendation": "run_procurement_report",
    "mcp": "get_supplier",
}


async def main(scenario: str) -> int:
    from google.adk import Runner
    from google.genai import types

    from agents.orchestrator_agent import orchestrator_agent
    from backend.services import artifact_service, session_service

    prompt = PROMPTS[scenario]
    expected = EXPECTED[scenario]
    session_id = f"diag-{time.time_ns()}"

    await session_service.create_session(
        app_name=settings.app_name, user_id="diag", session_id=session_id
    )
    runner = Runner(
        app_name=settings.app_name,
        agent=orchestrator_agent,
        session_service=session_service,
        artifact_service=artifact_service,
    )
    message = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])

    print(f"=== scenario={scenario} expected_tool={expected} model={settings.model_name} ===")
    calls: list[dict] = []
    captured = False
    started = time.monotonic()

    try:
        async for event in runner.run_async(
            user_id="diag", session_id=session_id, new_message=message
        ):
            author = getattr(event, "author", None)

            for call in event.get_function_calls() or []:
                args = getattr(call, "args", None) or {}
                calls.append({"author": author, "name": call.name, "args": args})
                snippet = json.dumps(args)[:220]
                print(f"  CALL  [{author}] {call.name}  args={snippet}")

            for resp in event.get_function_responses() or []:
                payload = getattr(resp, "response", None)
                size = len(json.dumps(payload, default=str))
                matched = "MATCH" if resp.name == expected else "other"
                print(
                    f"  RESP  [{author}] {resp.name}  ({size} chars, {matched})"
                )
                if resp.name == expected:
                    captured = True

            content = getattr(event, "content", None)
            if content and getattr(content, "parts", None):
                for part in content.parts:
                    text = getattr(part, "text", None)
                    if text and text.strip():
                        print(f"  TEXT  [{author}] {text.strip()[:200]}")

            if getattr(event, "error_code", None):
                print(f"  ERROR [{author}] {event.error_code}: {event.error_message}")
    except Exception as exc:  # noqa: BLE001 - diagnostics must not crash
        print(f"  EXCEPTION: {type(exc).__name__}: {str(exc)[:400]}")

    elapsed = time.monotonic() - started
    print(f"--- captured={captured}  calls={len(calls)}  elapsed={elapsed:.1f}s")
    return 0 if captured else 1


if __name__ == "__main__":
    scenario = sys.argv[1] if len(sys.argv) > 1 else "risk"
    if scenario not in PROMPTS:
        print(f"unknown scenario '{scenario}'; choose from {sorted(PROMPTS)}")
        raise SystemExit(2)
    raise SystemExit(asyncio.run(main(scenario)))
