"""Shared helpers: load the cases, run an engine, compare a result with a case."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agents.negotiation_agent import run_negotiation_strategy
from agents.recommendation_agent import run_procurement_report
from agents.rfq_agent import run_rfq_comparison
from agents.risk_agent import run_risk_comparison
from agents.supplier_agent import run_combined_supplier_evaluation, run_supplier_comparison

CASES_DIR = Path(__file__).resolve().parent / "cases"
# Results are rounded to 1 or 2 decimals, so allow that much difference.
TOLERANCE = 0.0051


@dataclass(frozen=True)
class Workflow:
    agent: str  # the specialist the orchestrator should choose
    engine: Callable[..., dict[str, Any]]


WORKFLOWS: dict[str, Workflow] = {
    "supplier-evaluation": Workflow("Supplier_Agent", run_combined_supplier_evaluation),
    "supplier-comparison": Workflow("Supplier_Agent", run_supplier_comparison),
    "rfq-analysis": Workflow("RFQ_Agent", run_rfq_comparison),
    "risk-assessment": Workflow("Risk_Agent", run_risk_comparison),
    "negotiation-strategy": Workflow("Negotiation_Agent", run_negotiation_strategy),
    "procurement-recommendation": Workflow("Recommendation_Agent", run_procurement_report),
}


def load_cases() -> list[dict[str, Any]]:
    """Read every case, in a fixed order."""
    cases: list[dict[str, Any]] = []
    for path in sorted(CASES_DIR.glob("*.json")):
        cases.extend(json.loads(path.read_text(encoding="utf-8")))
    return cases


def run_engine(case: dict[str, Any]) -> dict[str, Any]:
    return WORKFLOWS[case["workflow"]].engine(**case["request"])


def _lookup(result: Any, path: str) -> Any:
    """Follow a path such as ``rankings.0.supplier_name``."""
    for key in path.split("."):
        result = result[int(key)] if isinstance(result, list) else result[key]
    return result


def mismatches(result: dict[str, Any], expected: dict[str, Any]) -> list[str]:
    """Describe every expected value that the result does not have."""
    problems = []
    for path, want in expected.items():
        try:
            got = _lookup(result, path)
        except (KeyError, IndexError, TypeError):
            problems.append(f"{path}: missing")
            continue
        is_number = isinstance(want, (int, float)) and not isinstance(want, bool)
        if is_number and isinstance(got, (int, float)):
            matches = abs(got - want) <= TOLERANCE
        else:
            matches = got == want
        if not matches:
            problems.append(f"{path}: expected {want!r}, got {got!r}")
    return problems
