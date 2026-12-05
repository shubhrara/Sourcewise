"""Tests for the catalogue -> SourceWise supplier mapping.

The bridge is only useful if its output is accepted by the skill engines, so
these tests assert both the shape and the downstream consumption.
"""

from __future__ import annotations

import pytest

from agents.risk_agent import run_risk_assessment
from agents.supplier_agent import run_combined_supplier_evaluation
from skills.risk_assessment_skill.scripts.risk_engine import InsufficientRiskDataError
from mcp_server import mapping
from mcp_server.db_service import (
    get_supplier_procurement_inputs,
    search_suppliers_for_procurement,
)

REQUIRED_KEYS = {
    "supplier_id",
    "supplier_name",
    "country",
    "region",
    "industry",
    "years_in_business",
    "annual_revenue_usd",
    "credit_rating",
    "on_time_delivery_pct",
    "defect_rate_pct",
    "current_utilisation_pct",
    "certifications",
    "export_control_compliant",
    "single_source_risk",
    "geographic_risk_score",
    "esg_score",
    "scores",
    "source",
}


def test_credit_rating_bands_are_monotonic():
    assert mapping.credit_rating_from_trust(95) == "AA"
    assert mapping.credit_rating_from_trust(85) == "A+"
    assert mapping.credit_rating_from_trust(65) == "BBB"
    assert mapping.credit_rating_from_trust(0) == "NR"
    assert mapping.credit_rating_from_trust(None) == "NR"


@pytest.mark.parametrize(
    "lead_time,expected",
    [(10, 96.0), (14, 92.0), (20, 87.0), (28, 82.0), (45, 76.0)],
)
def test_on_time_delivery_tracks_lead_time(lead_time, expected):
    assert mapping.on_time_delivery_from_lead_time(lead_time) == expected


def test_derived_metrics_stay_in_range():
    for rating in (3.0, 3.9, 4.5, 4.9):
        assert 0.1 <= mapping.defect_rate_from_rating(rating) <= 6.0
        assert 40.0 <= mapping.utilisation_from_rating(rating) <= 97.0


def test_mapping_requires_exactly_five_scored_dimensions():
    supplier = {"supplier_id": 1, "company_name": "X", "city": "Y", "state": "Z",
                "years_in_business": 5, "rating": 4.5}
    model = mapping.to_supplier_model(
        supplier, [{"product_name": "Bamboo Bottle", "base_unit_price": 200,
                    "lead_time_days": 15, "category": "BOTTLES"}],
        {"trust_score": 80, "gst_verified": 1, "iso_certified": 1, "export_license": 0},
    )

    # The scoring skill treats every key in `scores` as a dimension, so no
    # non-dimension keys may appear here.
    assert set(model["scores"]) == {
        "quality",
        "delivery",
        "capacity",
        "financial",
        "compliance",
    }
    assert model["catalogue_rating"] == 4.5


def test_catalogue_supplier_is_accepted_by_scoring_and_risk_reports_gaps():
    """Scoring works from catalogue signals; a 10-dimension risk score does not.

    A product catalogue cannot evidence geopolitical, cyber, continuity or
    natural-disaster exposure. The old engine substituted defaults and returned
    a composite anyway; it now names the dimensions it cannot assess.
    """
    model = get_supplier_procurement_inputs(1)
    assert model is not None
    assert REQUIRED_KEYS <= set(model)

    evaluation = run_combined_supplier_evaluation(model)
    assert 0 <= evaluation["profile"]["scores"]["composite"] <= 100

    with pytest.raises(InsufficientRiskDataError) as excinfo:
        run_risk_assessment(model)
    assert {
        "geopolitical_risk",
        "cybersecurity_risk",
        "business_continuity_risk",
        "natural_disaster_exposure",
    } <= set(excinfo.value.missing_dimensions)
    assert "No defaults were substituted" in str(excinfo.value)


def test_unknown_supplier_returns_none():
    assert get_supplier_procurement_inputs(10_000_000) is None


def test_search_returns_translated_suppliers():
    results = search_suppliers_for_procurement(limit=3)

    assert len(results) == 3
    assert all(REQUIRED_KEYS <= set(item) for item in results)
    assert all(item["source"]["data_source"] == "sqlite:data/sourcewise.db" for item in results)
