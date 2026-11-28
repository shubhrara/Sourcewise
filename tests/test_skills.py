"""Deterministic skill-engine coverage.

These are the functions every specialist agent exposes as a tool, so testing
them directly covers both the tool path and the fallback path.
"""

from __future__ import annotations

from agents.negotiation_agent import run_negotiation_strategy
from agents.recommendation_agent import run_procurement_report
from agents.rfq_agent import run_rfq_comparison
from agents.risk_agent import run_risk_comparison
from agents.supplier_agent import run_combined_supplier_evaluation, run_supplier_comparison
from conftest import (
    SAMPLE_NEGOTIATION,
    SAMPLE_QUOTES,
    SAMPLE_RFQ,
    SAMPLE_SUPPLIER,
)


def test_supplier_evaluation_returns_profile_and_scorecard():
    result = run_combined_supplier_evaluation(SAMPLE_SUPPLIER)

    assert set(result) == {"profile", "scorecard"}
    profile = result["profile"]
    assert profile["supplier_name"] == "TechSemi Solutions"
    assert 0 <= profile["scores"]["composite"] <= 100
    assert set(profile["scores"]) >= {
        "delivery",
        "quality",
        "capacity",
        "financial",
        "compliance",
    }
    assert profile["recommendation"]
    # The profile composite and the scorecard composite use different weighting
    # strategies (fixed vs category weights), so they are independently valid.
    assert 0 <= result["scorecard"]["composite_score"] <= 100
    assert result["scorecard"]["recommendation_tier"]


def test_supplier_evaluation_derives_scores_when_absent():
    payload = {k: v for k, v in SAMPLE_SUPPLIER.items() if k != "scores"}

    result = run_combined_supplier_evaluation(payload)

    # Scores must still be produced when the caller supplies only raw metrics.
    assert result["profile"]["scores"]["composite"] > 0
    delivery = result["scorecard"]["dimension_scores"]["delivery"]
    assert isinstance(delivery, dict)
    assert delivery["raw_score"] > 0


def test_supplier_comparison_ranks_every_input():
    second = dict(SAMPLE_SUPPLIER, supplier_id="SUP-002", supplier_name="Vanguard")
    result = run_supplier_comparison([SAMPLE_SUPPLIER, second])

    assert len(result["rankings"]) == 2
    assert [row["rank"] for row in result["rankings"]] == [1, 2]
    assert len(result["scorecards"]) == 2


def test_rfq_comparison_identifies_best_supplier():
    result = run_rfq_comparison(SAMPLE_RFQ, SAMPLE_QUOTES)

    assert result["total_quotes_analyzed"] == 2
    assert result["best_overall_supplier"] in {
        "TechSemi Solutions",
        "Vanguard Precision",
    }
    for evaluation in result["evaluations"]:
        assert evaluation["completeness"]["completeness_pct"] >= 0
        assert evaluation["commercial_eval"]["unit_price"] > 0


def test_risk_assessment_covers_all_suppliers():
    result = run_risk_comparison([SAMPLE_SUPPLIER])

    assert len(result["assessments"]) == 1
    assessment = result["assessments"][0]
    assert 0 <= assessment["overall_risk_score"] <= 100
    assert assessment["overall_risk_rating"]


def test_negotiation_strategy_produces_pricing_bands():
    result = run_negotiation_strategy(SAMPLE_NEGOTIATION)

    objectives = result["objectives"]
    assert objectives["walk_away_price"] >= objectives["target_unit_price"]
    assert result["leverage"]["kraljic_quadrant"] in {
        "Leverage",
        "Strategic",
        "Non-Critical",
        "Bottleneck",
    }
    assert result["primary_tactics"]


def test_profile_carries_descriptive_context_for_the_ui():
    """The API contract must include the descriptive attributes the UI renders."""
    profile = run_combined_supplier_evaluation(SAMPLE_SUPPLIER)["profile"]

    assert profile["country"] == "United States"
    assert profile["industry"] == "Semiconductor manufacturing"
    assert profile["certifications"] == ["ISO 9001", "ISO 14001", "ISO 27001"]
    assert profile["credit_rating"] == "A+"
    assert profile["annual_revenue_usd"] == 450_000_000.0
    # Risk detail is a keyed map, not a list of strings.
    assert isinstance(profile["risks"], dict)
    assert all(
        {"flag", "severity", "reason"} <= set(detail)
        for detail in profile["risks"].values()
    )
    assert isinstance(profile["flags"], dict)


def test_profile_defaults_when_context_is_missing():
    minimal = {"supplier_id": "SUP-X", "supplier_name": "Minimal Co"}

    profile = run_combined_supplier_evaluation(minimal)["profile"]

    assert profile["country"] == "Unknown"
    assert profile["certifications"] == []
    assert profile["credit_rating"] == "NR"


def test_procurement_report_renders_markdown():
    metadata = {"report_id": "RP-1", "title": "Test report", "category": "Electronics"}
    suppliers = [
        {
            "supplier_id": "SUP-001",
            "supplier_name": "TechSemi Solutions",
            "country": "United States",
            "scorecard_score": 92.0,
            "overall_risk_score": 25.0,
            "procurement_decision": "Preferred Supplier",
        }
    ]

    result = run_procurement_report(metadata, suppliers)

    assert result["recommendation"]["recommended_winner_name"] == "TechSemi Solutions"
    assert len(result["markdown_content"]) > 200
