"""Regression tests for the ten-dimension risk assessment correction (D9).

The supplier's own 0-10 risk scores are the input. The engine must convert them
to 0-100, apply the published weights unchanged, and refuse to produce an
overall score when a dimension has neither a supplied score nor the documented
raw signals needed to infer it.

Expected values below are calculated independently from the published weights,
not read back from the engine.
"""

from __future__ import annotations

import pytest

from agents.risk_agent import run_risk_assessment, run_risk_comparison
from skills.risk_assessment_skill.scripts.risk_engine import (
    DEFAULT_RISK_WEIGHTS,
    InvalidRiskInputError,
    InsufficientRiskDataError,
)

# Published weights, copied here so the test fails if the engine's weights move.
PUBLISHED_WEIGHTS = {
    "financial_risk": 0.15,
    "operational_risk": 0.15,
    "geographic_risk": 0.10,
    "geopolitical_risk": 0.10,
    "supplier_dependency": 0.10,
    "esg_risk": 0.05,
    "compliance_risk": 0.15,
    "cybersecurity_risk": 0.05,
    "business_continuity_risk": 0.10,
    "natural_disaster_exposure": 0.05,
}

# The SUP-104 payload used in the production QA run. Values are 0-10.
SUPPLIER_WITH_TEN_DIMENSIONS = {
    "supplier_id": "SUP-104",
    "supplier_name": "Volt Components (Shenzhen) Co.",
    "financial_risk": 4.1,
    "operational_risk": 5.2,
    "geographic_risk": 6.4,
    "esg_risk": 5.8,
    "cybersecurity_risk": 6.9,
    "compliance_risk": 4.8,
    "business_continuity_risk": 7.2,
    "supply_chain_risk": 6.1,
    "political_risk": 6.8,
    "natural_disaster_risk": 5.4,
}

FULL_RAW_SIGNALS = {
    "supplier_id": "SUP-RAW",
    "supplier_name": "Raw Signals Ltd",
    "country": "Germany",
    "credit_rating": "A",
    "years_in_business": 12,
    "on_time_delivery_pct": 95.0,
    "defect_rate_pct": 1.0,
    "capacity_utilisation_pct": 80.0,
    "single_source": False,
    "geographic_risk_score": 2.0,
    "geopolitical_index": 1.5,
    "esg_score": 80.0,
    "regulatory_violations_3y": 0,
    "has_cyber_cert": True,
    "has_bcp_plan": True,
    "natural_disaster_exposure_score": 2.0,
}


def _independent_overall(scores: dict[str, float]) -> float:
    """Recompute the overall score independently of the engine."""
    values = {
        "financial_risk": scores["financial_risk"],
        "operational_risk": scores["operational_risk"],
        "geographic_risk": scores["geographic_risk"],
        "geopolitical_risk": scores["political_risk"],
        "supplier_dependency": scores["supply_chain_risk"],
        "esg_risk": scores["esg_risk"],
        "compliance_risk": scores["compliance_risk"],
        "cybersecurity_risk": scores["cybersecurity_risk"],
        "business_continuity_risk": scores["business_continuity_risk"],
        "natural_disaster_exposure": scores["natural_disaster_risk"],
    }
    return round(sum(values[d] * 10.0 * PUBLISHED_WEIGHTS[d] for d in values), 1)


def test_published_weights_are_unchanged():
    assert DEFAULT_RISK_WEIGHTS == PUBLISHED_WEIGHTS
    assert sum(PUBLISHED_WEIGHTS.values()) == pytest.approx(1.0)


def test_ten_supplied_dimensions_match_independent_weighted_score():
    expected = _independent_overall(SUPPLIER_WITH_TEN_DIMENSIONS)
    assert expected == 56.7  # 0-10 scores converted to 0-100 first.

    result = run_risk_assessment(SUPPLIER_WITH_TEN_DIMENSIONS)

    assert result["overall_risk_score"] == expected
    assert result["overall_risk_rating"] == "High"
    assert result["dimension_weights"] == PUBLISHED_WEIGHTS
    assert result["inferred_dimensions"] == []
    assert len(result["supplied_dimensions"]) == 10


@pytest.mark.parametrize(
    "supplier_field,dimension,expected",
    [
        ("financial_risk", "financial_risk", 41.0),
        ("operational_risk", "operational_risk", 52.0),
        ("geographic_risk", "geographic_risk", 64.0),
        ("esg_risk", "esg_risk", 58.0),
        ("cybersecurity_risk", "cybersecurity_risk", 69.0),
        ("compliance_risk", "compliance_risk", 48.0),
        ("business_continuity_risk", "business_continuity_risk", 72.0),
        ("supply_chain_risk", "supplier_dependency", 61.0),
        ("political_risk", "geopolitical_risk", 68.0),
        ("natural_disaster_risk", "natural_disaster_exposure", 54.0),
    ],
)
def test_each_dimension_converts_from_ten_point_scale(
    supplier_field, dimension, expected
):
    result = run_risk_assessment(SUPPLIER_WITH_TEN_DIMENSIONS)
    detail = result["dimension_risks"][dimension]

    assert detail["risk_score"] == expected
    assert detail["score_source"] == "supplier_provided"
    assert detail["inputs_used"] == [supplier_field]


@pytest.mark.parametrize(
    "score,expected",
    [(0.0, 0.0), (4.1, 41.0), (6.4, 64.0), (10.0, 100.0)],
)
def test_scale_conversion_boundaries(score, expected):
    payload = dict(SUPPLIER_WITH_TEN_DIMENSIONS)
    payload["financial_risk"] = score

    result = run_risk_assessment(payload)

    assert result["dimension_risks"]["financial_risk"]["risk_score"] == expected


def test_missing_all_dimensions_raises_instead_of_returning_a_default_score():
    payload = {
        "supplier_id": "SUP-104",
        "supplier_name": "Volt Components (Shenzhen) Co.",
    }

    with pytest.raises(InsufficientRiskDataError) as excinfo:
        run_risk_assessment(payload)

    # The old engine returned 44.2/Medium for exactly this payload.
    assert len(excinfo.value.missing_dimensions) == 10
    assert "No defaults were substituted" in str(excinfo.value)
    assert "credit_rating" in str(excinfo.value)


def test_partial_data_names_the_missing_dimension_and_required_inputs():
    payload = dict(SUPPLIER_WITH_TEN_DIMENSIONS)
    payload.pop("natural_disaster_risk")

    with pytest.raises(InsufficientRiskDataError) as excinfo:
        run_risk_assessment(payload)

    assert excinfo.value.missing_dimensions == ["natural_disaster_exposure"]
    assert "natural_disaster_risk" in str(excinfo.value)


@pytest.mark.parametrize("bad_value", [10.1, -0.1, "high", True])
def test_invalid_supplied_score_is_rejected(bad_value):
    payload = dict(SUPPLIER_WITH_TEN_DIMENSIONS)
    payload["financial_risk"] = bad_value

    with pytest.raises(InvalidRiskInputError):
        run_risk_assessment(payload)


def test_nr_credit_rating_is_not_treated_as_a_known_rating():
    payload = dict(FULL_RAW_SIGNALS)
    payload["credit_rating"] = "NR"

    with pytest.raises(InsufficientRiskDataError) as excinfo:
        run_risk_assessment(payload)

    assert excinfo.value.missing_dimensions == ["financial_risk"]


def test_missing_operating_history_is_not_imputed_as_five_years():
    payload = dict(FULL_RAW_SIGNALS)
    payload.pop("years_in_business")

    with pytest.raises(InsufficientRiskDataError) as excinfo:
        run_risk_assessment(payload)

    assert excinfo.value.missing_dimensions == ["financial_risk"]


def test_full_raw_signals_are_inferred_and_labelled():
    result = run_risk_assessment(FULL_RAW_SIGNALS)

    assert result["supplied_dimensions"] == []
    assert len(result["inferred_dimensions"]) == 10
    assert all(
        detail["score_source"] == "inferred"
        for detail in result["dimension_risks"].values()
    )
    assert "geographic_risk_score" in result["dimension_risks"]["geographic_risk"]["inputs_used"]
    assert "credit_rating" in result["dimension_risks"]["financial_risk"]["inputs_used"]


def test_missing_capacity_utilisation_is_flagged_as_imputed():
    payload = dict(FULL_RAW_SIGNALS)
    payload.pop("capacity_utilisation_pct")

    result = run_risk_assessment(payload)

    assert result["dimension_risks"]["operational_risk"]["imputed_inputs"] == [
        "capacity_utilisation_pct not supplied; the >90% utilisation penalty was not applied."
    ]
    assert any("capacity_utilisation_pct" in note for note in result["imputed_inputs"])


def test_country_is_not_invented_for_supplied_geographic_score():
    payload = dict(SUPPLIER_WITH_TEN_DIMENSIONS)
    payload.pop("country", None)

    result = run_risk_assessment(payload)
    driver = result["dimension_risks"]["geographic_risk"]["primary_driver"]

    assert "Unknown" not in driver
    assert "country" not in driver.lower()


def test_custom_weights_must_cover_all_ten_dimensions():
    partial = {"financial_risk": 1.0}

    with pytest.raises(InvalidRiskInputError):
        run_risk_assessment(SUPPLIER_WITH_TEN_DIMENSIONS, custom_weights=partial)


def test_risk_comparison_ranks_supplied_dimensions():
    other = dict(SUPPLIER_WITH_TEN_DIMENSIONS)
    other.update(supplier_id="SUP-999", supplier_name="Lower Risk Co.")
    other.update({key: 1.0 for key in other if key.endswith("_risk")})

    report = run_risk_comparison([SUPPLIER_WITH_TEN_DIMENSIONS, other])

    assert report["lowest_risk_supplier"] == "Lower Risk Co."
    assert report["rankings"][0]["supplier_id"] == "SUP-999"


def test_api_returns_422_with_missing_dimensions(api_client):
    response = api_client.post(
        "/api/risk-assessment",
        json={"suppliers": [{"supplier_id": "SUP-104", "supplier_name": "Volt"}]},
    )

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "insufficient_risk_data"
    assert len(detail["missing_dimensions"]) == 10


def test_api_returns_the_independent_score_for_complete_input(api_client):
    response = api_client.post(
        "/api/risk-assessment", json={"suppliers": [SUPPLIER_WITH_TEN_DIMENSIONS]}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["assessments"][0]["overall_risk_score"] == 56.7
