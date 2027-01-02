"""Shared pytest fixtures for the SourceWise test suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


SAMPLE_SUPPLIER = {
    "supplier_id": "SUP-001",
    "supplier_name": "TechSemi Solutions",
    "country": "United States",
    "region": "North America",
    "industry": "Semiconductor manufacturing",
    "years_in_business": 18,
    "annual_revenue_usd": 450_000_000.0,
    "credit_rating": "A+",
    "on_time_delivery_pct": 96.5,
    "defect_rate_pct": 0.4,
    "current_utilisation_pct": 78.0,
    "certifications": ["ISO 9001", "ISO 14001", "ISO 27001"],
    "regulatory_violations_last_3y": 0,
    "export_control_compliant": True,
    "single_source_risk": False,
    "geographic_risk_score": 3.5,
    "geopolitical_index": 1.2,
    "esg_score": 88.0,
    "has_cyber_cert": True,
    "has_bcp_plan": True,
    "natural_disaster_exposure_score": 2.0,
    "scores": {
        "quality": 95.0,
        "delivery": 92.0,
        "capacity": 85.0,
        "financial": 90.0,
        "compliance": 95.0,
    },
}

SAMPLE_RFQ = {
    "rfq_id": "RFQ-TEST-1",
    "title": "Microcontroller sourcing",
    "buyer_name": "Test Buyer",
    "target_unit_price": 42.5,
    "target_lead_time_days": 21,
    "target_payment_terms_days": 60,
    "required_incoterms": "DDP",
    "required_quantity": 25_000,
    "currency": "USD",
    "required_certifications": ["ISO 9001"],
}

SAMPLE_QUOTES = [
    {
        "quote_id": "Q-1",
        "supplier_id": "SUP-001",
        "supplier_name": "TechSemi Solutions",
        "unit_price": 40.0,
        "total_price": 1_000_000.0,
        "moq": 5_000,
        "lead_time_days": 18,
        "incoterms": "DDP",
        "payment_terms_days": 60,
        "currency": "USD",
        "certifications_provided": ["ISO 9001"],
    },
    {
        "quote_id": "Q-2",
        "supplier_id": "SUP-002",
        "supplier_name": "Vanguard Precision",
        "unit_price": 44.2,
        "total_price": 1_105_000.0,
        "moq": 2_500,
        "lead_time_days": 20,
        "incoterms": "DDP",
        "payment_terms_days": 45,
        "currency": "USD",
        "certifications_provided": ["ISO 9001"],
    },
]

SAMPLE_NEGOTIATION = {
    "supplier_id": "SUP-001",
    "supplier_name": "TechSemi Solutions",
    "quoted_unit_price": 40.0,
    "benchmark_unit_price": 42.5,
    "annual_volume": 25_000,
    "total_contract_value": 1_000_000.0,
    "supplier_score": 92.0,
}


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    """Point the persistence layer at a throwaway SQLite file."""
    import backend.database as database

    db_path = tmp_path / "test.db"
    monkeypatch.setattr(database, "DB_DIR", tmp_path)
    monkeypatch.setattr(database, "DB_PATH", db_path)
    return db_path


@pytest.fixture
def api_client(isolated_db, monkeypatch):
    """A TestClient whose ADK path is stubbed out.

    The stub returns ``(None, ["SourceWise_Orchestrator"], [])``, which is the
    same signal the real runner produces when the orchestrator finishes without
    invoking a specialist tool. That exercises the deterministic path without
    making network calls. Tests that need the ADK path override the stub.
    """
    import backend.ai_summary as ai_summary
    import backend.llm_runner as llm_runner
    from backend.config import settings

    async def no_tool_result(prompt, tool_names):
        return None, ["SourceWise_Orchestrator"], []

    monkeypatch.setattr(settings, "llm_max_attempts", 1)
    monkeypatch.setattr(settings, "llm_backoff_seconds", 0.0)
    monkeypatch.setattr(llm_runner, "_run_adk_once", no_tool_result)

    async def no_summary(prompt):
        raise RuntimeError("tests must not call a model")

    monkeypatch.setattr(ai_summary, "_generate_text", no_summary)

    from fastapi.testclient import TestClient

    from backend.main import app

    with TestClient(app) as client:
        yield client
