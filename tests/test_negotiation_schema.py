"""Regression tests for the negotiation tool schema (D-07).

Background: ``run_negotiation_strategy`` used to take ``negotiation_data:
dict[str, Any]``. The generated declaration for that annotation is

    {"type": "object", "additionalProperties": true}

with no properties, no required list and no enums, so the model had to build a
15-key object from prose. Two ADK attempts died with MALFORMED_FUNCTION_CALL
(see artifacts/verification/logs/backend_adk_closure.log). The tool now declares
a Pydantic model, which the generator expands into a real schema.

Nothing here spends model quota: these tests inspect the declaration and call
the pure-Python skill engine.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from agents.negotiation_agent import (
    NegotiationData,
    _build_negotiation_input,
    run_negotiation_comparison,
    run_negotiation_strategy,
)

EXPECTED_FIELDS = {
    "supplier_id",
    "supplier_name",
    "quoted_unit_price",
    "benchmark_unit_price",
    "annual_volume",
    "total_contract_value",
    "supplier_score",
    "quality_score",
    "delivery_score",
    "market_structure",
    "switching_cost_level",
    "has_alternative_supplier",
    "alternative_unit_price",
    "current_payment_terms_days",
    "target_payment_terms_days",
}


def _declaration():
    from google.adk.tools.function_tool import FunctionTool

    return FunctionTool(run_negotiation_strategy)._get_declaration().parameters_json_schema


def test_declaration_describes_every_field():
    """The schema the model receives must name the fields, not just 'object'."""
    schema = _declaration()
    data = schema["properties"]["negotiation_data"]

    # Pydantic models are emitted as a $ref into $defs.
    target = schema["$defs"][data["$ref"].split("/")[-1]] if "$ref" in data else data

    assert set(target["properties"]) == EXPECTED_FIELDS
    assert target["required"] == ["supplier_id", "quoted_unit_price"]
    # Enums are what stop the model inventing "moderate" or "semi-competitive".
    assert target["properties"]["market_structure"]["enum"] == [
        "monopoly",
        "oligopoly",
        "competitive",
        "buyers_market",
    ]
    assert target["properties"]["switching_cost_level"]["enum"] == [
        "low",
        "medium",
        "high",
        "prohibitive",
    ]


def test_declaration_is_no_longer_a_bare_additional_properties_object():
    schema = _declaration()
    data = schema["properties"]["negotiation_data"]

    assert not (data.get("type") == "object" and "properties" not in data), (
        "negotiation_data regressed to an untyped object schema"
    )


def test_plain_dict_still_works():
    """Back-compat: every existing caller passes a dict."""
    result = run_negotiation_strategy(
        {
            "supplier_id": "SUP-001",
            "supplier_name": "TechSemi Solutions",
            "quoted_unit_price": 40.0,
            "benchmark_unit_price": 42.5,
            "annual_volume": 25_000,
        }
    )

    assert result["objectives"]["target_unit_price"] > 0
    assert result["leverage"]["kraljic_quadrant"]


def test_model_instance_is_accepted():
    data = NegotiationData(supplier_id="SUP-002", quoted_unit_price=12.5)

    assert _build_negotiation_input(data).supplier_id == "SUP-002"
    assert run_negotiation_strategy(data)["objectives"]["target_unit_price"] > 0


def test_string_numbers_are_coerced_rather_than_rejected():
    """Models routinely emit numbers as strings; that must not fail the run."""
    data = _build_negotiation_input(
        {"supplier_id": "SUP-003", "quoted_unit_price": "19.5", "annual_volume": "1000"}
    )

    assert data.quoted_unit_price == 19.5
    assert data.annual_volume == 1000


def test_invalid_enum_names_the_offending_field():
    """A guess now produces a field-level error the model can correct."""
    with pytest.raises(ValidationError) as exc:
        _build_negotiation_input(
            {
                "supplier_id": "SUP-004",
                "quoted_unit_price": 10.0,
                "market_structure": "semi-competitive",
            }
        )

    message = str(exc.value)
    assert "market_structure" in message
    assert "Input should be" in message


def test_missing_required_field_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _build_negotiation_input({"supplier_name": "No Price Ltd"})

    assert "quoted_unit_price" in str(exc.value)


def test_defaults_fill_omitted_fields():
    data = _build_negotiation_input({"supplier_id": "SUP-005", "quoted_unit_price": 5.0})

    assert data.market_structure == "competitive"
    assert data.switching_cost_level == "medium"
    assert data.current_payment_terms_days == 30
    assert data.target_payment_terms_days == 60


def test_comparison_still_accepts_a_list_of_dicts():
    report = run_negotiation_comparison(
        [
            {"supplier_id": "SUP-001", "quoted_unit_price": 40.0},
            {"supplier_id": "SUP-002", "quoted_unit_price": 44.2},
        ]
    )

    assert len(report["strategies"]) == 2
