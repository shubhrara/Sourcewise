"""Regression tests for the negotiation walk-away correction (D10).

Walk-away is the buyer's reservation price: the highest unit price at which the
deal is still better than the best alternative. It is derived from an
executable alternative first, then the market benchmark, then the current
quote. It is *not* a fixed discount off the quote, and it may legitimately be
below the quote.

Every plan must keep the band ordered as stretch <= target <= walk-away and must
say plainly when the current quote should be rejected.
"""

from __future__ import annotations

import pytest

from agents.negotiation_agent import run_negotiation_strategy
from skills.negotiation_strategy_skill.scripts.negotiation_engine import (
    NegotiationInput,
    compare_negotiation_strategies,
    generate_negotiation_strategy,
)

MERIDIAN = {
    "supplier_id": "SUP-101",
    "supplier_name": "Meridian Alloy Works",
    "quoted_unit_price": 18.10,
    "benchmark_unit_price": 18.40,
    "annual_volume": 25000,
    "total_contract_value": 452500,
    "supplier_score": 89.0,
    "quality_score": 86.0,
    "delivery_score": 88.0,
    "market_structure": "competitive",
    "switching_cost_level": "medium",
    "has_alternative_supplier": True,
    "alternative_unit_price": 19.35,
    "current_payment_terms_days": 45,
    "target_payment_terms_days": 60,
}


def _plan(**overrides):
    return generate_negotiation_strategy(NegotiationInput(**{**MERIDIAN, **overrides}))


def _assert_ordered(objectives):
    assert objectives.stretch_target_price <= objectives.target_unit_price
    assert objectives.target_unit_price <= objectives.walk_away_price


def test_qa_scenario_reservation_price_is_the_alternative_not_a_discount():
    plan = _plan()

    assert plan.leverage.net_leverage == "buyer_dominant"
    assert plan.batna.batna_strength == "Weak"  # alternative is above the quote
    assert plan.objectives.target_unit_price == 16.29
    assert plan.objectives.stretch_target_price == 15.39
    # The old engine returned 17.56 (quoted * 0.97) even though the only
    # alternative costs 19.35.
    assert plan.objectives.walk_away_price == 19.35
    assert plan.objectives.quote_vs_walk_away == "at_or_below_walk_away"
    assert "reservation price" in plan.objectives.recommendation
    assert plan.objectives.total_target_savings_usd == 45250.0
    _assert_ordered(plan.objectives)


def test_quote_above_the_acceptable_maximum_must_be_rejected():
    plan = _plan(alternative_unit_price=16.00)  # cheaper, executable alternative
    objectives = plan.objectives

    assert objectives.quote_vs_walk_away == "above_walk_away"
    assert objectives.walk_away_price == 16.00
    assert objectives.walk_away_price < MERIDIAN["quoted_unit_price"]
    # Target cannot sit above the buyer's own ceiling.
    assert objectives.target_unit_price == 16.00
    assert "Reject the current quote" in objectives.recommendation
    assert "execute the alternative" in objectives.recommendation
    assert "Reject the current quote" in plan.recommended_opening_move
    _assert_ordered(objectives)


def test_quote_below_the_acceptable_maximum_is_acceptable_but_improvable():
    plan = _plan(alternative_unit_price=20.00)
    objectives = plan.objectives

    assert objectives.quote_vs_walk_away == "at_or_below_walk_away"
    assert objectives.walk_away_price == 20.00
    assert objectives.walk_away_price > MERIDIAN["quoted_unit_price"]
    assert "acceptable to sign at or below the reservation price" in objectives.recommendation
    _assert_ordered(objectives)


def test_buyer_dominant_market_keeps_the_aggressive_target():
    plan = _plan(market_structure="buyers_market", switching_cost_level="low")

    assert plan.leverage.net_leverage == "buyer_dominant"
    assert plan.objectives.target_unit_price == pytest.approx(16.29)
    assert plan.objectives.stretch_target_price == pytest.approx(15.39)


def test_supplier_dominant_market_uses_benchmark_as_reservation_when_no_alternative():
    plan = _plan(
        market_structure="monopoly",
        switching_cost_level="prohibitive",
        has_alternative_supplier=False,
        alternative_unit_price=0,
    )

    assert plan.leverage.net_leverage == "supplier_dominant"
    assert plan.objectives.walk_away_price == 18.40
    assert "market benchmark" in plan.objectives.walk_away_basis
    assert plan.objectives.quote_vs_walk_away == "at_or_below_walk_away"
    assert plan.objectives.target_unit_price == pytest.approx(17.56)
    _assert_ordered(plan.objectives)


def test_supplier_dominant_market_can_still_reject_an_above_benchmark_quote():
    plan = _plan(
        market_structure="monopoly",
        switching_cost_level="prohibitive",
        has_alternative_supplier=False,
        alternative_unit_price=0,
        benchmark_unit_price=17.00,
    )

    assert plan.objectives.walk_away_price == 17.00
    assert plan.objectives.quote_vs_walk_away == "above_walk_away"
    assert "Reject the current quote" in plan.objectives.recommendation


def test_strong_batna_sets_a_low_reservation_price():
    plan = _plan(alternative_unit_price=16.50)

    assert plan.batna.batna_strength == "Strong"
    assert plan.objectives.walk_away_price == 16.50
    assert plan.objectives.quote_vs_walk_away == "above_walk_away"


def test_weak_batna_does_not_fabricate_a_ceiling_below_the_alternative():
    plan = _plan(alternative_unit_price=19.35)

    assert plan.batna.batna_strength == "Weak"
    assert plan.objectives.walk_away_price == 19.35
    assert plan.objectives.walk_away_price > MERIDIAN["quoted_unit_price"]


def test_no_benchmark_and_no_alternative_falls_back_to_the_quote_explicitly():
    plan = _plan(
        benchmark_unit_price=0,
        has_alternative_supplier=False,
        alternative_unit_price=0,
    )

    assert plan.objectives.walk_away_price == MERIDIAN["quoted_unit_price"]
    assert "neither a benchmark nor a qualified alternative" in plan.objectives.walk_away_basis
    _assert_ordered(plan.objectives)


@pytest.mark.parametrize(
    "overrides,message",
    [
        ({"quoted_unit_price": 0}, "quoted_unit_price must be greater than 0"),
        ({"quoted_unit_price": -1}, "quoted_unit_price must be greater than 0"),
        ({"annual_volume": -5}, "annual_volume cannot be negative"),
        ({"benchmark_unit_price": -0.01}, "benchmark_unit_price cannot be negative"),
        ({"alternative_unit_price": -1}, "alternative_unit_price cannot be negative"),
    ],
)
def test_invalid_input_is_rejected(overrides, message):
    with pytest.raises(ValueError) as excinfo:
        _plan(**overrides)

    assert message in str(excinfo.value)


def test_missing_volume_keeps_the_band_and_does_not_invent_savings():
    plan = _plan(annual_volume=0)

    assert plan.objectives.target_unit_price > 0
    assert plan.objectives.total_target_savings_usd == 0.0
    assert "Annual volume was not supplied" in plan.objectives.recommendation
    _assert_ordered(plan.objectives)


def test_comparison_summary_exposes_the_reservation_basis():
    other = dict(MERIDIAN)
    other.update(
        supplier_id="SUP-102",
        supplier_name="Nordwerk",
        quoted_unit_price=21.75,
        benchmark_unit_price=18.40,
        alternative_unit_price=0,
        has_alternative_supplier=False,
        market_structure="monopoly",
        switching_cost_level="prohibitive",
    )

    report = compare_negotiation_strategies(
        [NegotiationInput(**MERIDIAN), NegotiationInput(**other)]
    )

    for row in report.summary_table:
        assert row["walk_away_basis"]
        assert row["quote_vs_walk_away"] in {
            "above_walk_away",
            "at_or_below_walk_away",
        }


def test_api_returns_422_for_invalid_negotiation_input(api_client):
    response = api_client.post(
        "/api/negotiation-strategy",
        json={"negotiation_data": {**MERIDIAN, "annual_volume": -5}},
    )

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "invalid_negotiation_input"
    assert "annual_volume" in detail["message"]


def test_api_returns_ordered_band_for_the_qa_brief(api_client):
    response = api_client.post(
        "/api/negotiation-strategy", json={"negotiation_data": MERIDIAN}
    )

    assert response.status_code == 200, response.text
    objectives = response.json()["objectives"]
    assert objectives["walk_away_price"] == 19.35
    assert objectives["target_unit_price"] == 16.29
    assert objectives["stretch_target_price"] == 15.39
    assert objectives["quote_vs_walk_away"] == "at_or_below_walk_away"
    assert objectives["stretch_target_price"] <= objectives["target_unit_price"]
    assert objectives["target_unit_price"] <= objectives["walk_away_price"]
