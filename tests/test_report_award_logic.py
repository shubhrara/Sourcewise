"""Regression tests for the procurement award correction (D7).

The RFQ engine is run on the QA scenario (RFQ-2101, four quotes). Its real
tiers and breach flags are attached to the recommendation input, and the
composite score is recomputed independently from the published formula:

    35% scorecard + 35% RFQ tier component + 30% (100 - risk)

The report must use those results, never assert a scorecard rank the data does
not support, and never claim full compliance while disclosing a price or
lead-time variance.
"""

from __future__ import annotations

import pytest

from agents.recommendation_agent import run_procurement_report
from agents.rfq_agent import run_rfq_comparison

RFQ_2101 = {
    "rfq_id": "RFQ-2101",
    "title": "Precision-machined aluminium brackets, 6061-T6",
    "category": "Machined Components",
    "quantity": 25000,
    "target_unit_price": 18.4,
    "target_lead_time_days": 35,
    "target_payment_terms_days": 45,
    "required_incoterms": "DDP",
    "required_certifications": ["ISO 9001", "IATF 16949"],
}

QUOTES = [
    {
        "quote_id": "Q-2101-A",
        "rfq_id": "RFQ-2101",
        "supplier_id": "SUP-101",
        "supplier_name": "Meridian Alloy Works",
        "unit_price": 18.1,
        "moq": 5000,
        "lead_time_days": 34,
        "payment_terms_days": 45,
        "incoterms": "DDP",
        "certifications_provided": ["ISO 9001", "IATF 16949", "ISO 14001"],
    },
    {
        "quote_id": "Q-2101-B",
        "rfq_id": "RFQ-2101",
        "supplier_id": "SUP-102",
        "supplier_name": "Nordwerk Präzision GmbH",
        "unit_price": 21.75,
        "moq": 2500,
        "lead_time_days": 52,
        "payment_terms_days": 30,
        "incoterms": "DDP",
        "certifications_provided": [
            "ISO 9001",
            "IATF 16949",
            "ISO 14001",
            "ISO 45001",
            "AS9100",
        ],
    },
    {
        "quote_id": "Q-2101-C",
        "rfq_id": "RFQ-2101",
        "supplier_id": "SUP-111",
        "supplier_name": "Kraków Metal Forming Sp. z o.o.",
        "unit_price": 19.35,
        "moq": 4000,
        "lead_time_days": 31,
        "payment_terms_days": 45,
        "incoterms": "DDP",
        "certifications_provided": ["ISO 9001", "IATF 16949"],
    },
    {
        "quote_id": "Q-2101-D",
        "rfq_id": "RFQ-2101",
        "supplier_id": "SUP-107",
        "supplier_name": "Vellore Rubber & Seals",
        "unit_price": 17.6,
        "moq": 10000,
        "lead_time_days": 41,
        "payment_terms_days": 60,
        "incoterms": "DDP",
        "certifications_provided": ["ISO 9001"],
    },
]

SUPPLIER_SUMMARIES = [
    {
        "supplier_id": "SUP-101",
        "supplier_name": "Meridian Alloy Works",
        "country": "India",
        "scorecard_score": 88.4,
        "scorecard_label": "Good",
        "rfq_unit_price": 18.1,
        "rfq_total_cost": 452500,
        "rfq_lead_time_days": 34,
        "overall_risk_score": 31.0,
        "overall_risk_rating": "Medium",
        "negotiation_target_price": 17.35,
        "negotiation_walk_away": 18.4,
        "procurement_decision": "Award Winner",
    },
    {
        "supplier_id": "SUP-111",
        "supplier_name": "Kraków Metal Forming Sp. z o.o.",
        "country": "Poland",
        "scorecard_score": 84.1,
        "scorecard_label": "Good",
        "rfq_unit_price": 19.35,
        "rfq_total_cost": 483750,
        "rfq_lead_time_days": 31,
        "overall_risk_score": 27.0,
        "overall_risk_rating": "Low",
        "negotiation_target_price": 18.6,
        "negotiation_walk_away": 19.35,
        "procurement_decision": "Secondary Backup",
    },
    {
        "supplier_id": "SUP-102",
        "supplier_name": "Nordwerk Präzision GmbH",
        "country": "Germany",
        "scorecard_score": 86.7,
        "scorecard_label": "Good",
        "rfq_unit_price": 21.75,
        "rfq_total_cost": 543750,
        "rfq_lead_time_days": 52,
        "overall_risk_score": 18.0,
        "overall_risk_rating": "Low",
        "negotiation_target_price": 20.8,
        "negotiation_walk_away": 21.75,
        "procurement_decision": "Conditional Award",
    },
    {
        "supplier_id": "SUP-107",
        "supplier_name": "Vellore Rubber & Seals",
        "country": "India",
        "scorecard_score": 71.9,
        "scorecard_label": "Acceptable",
        "rfq_unit_price": 17.6,
        "rfq_total_cost": 440000,
        "rfq_lead_time_days": 41,
        "overall_risk_score": 58.0,
        "overall_risk_rating": "High",
        "negotiation_target_price": 17.1,
        "negotiation_walk_away": 17.6,
        "procurement_decision": "Disqualified",
    },
]

METADATA = {
    "report_id": "PR-2026-0114",
    "title": "Award recommendation — 6061-T6 mounting brackets (RFQ-2101)",
    "category": "Machined Components",
    "created_date": "2026-01-14",
}


def _recommendation():
    """Run the real RFQ engine and attach its evaluations to the summaries."""
    rfq_result = run_rfq_comparison(RFQ_2101, QUOTES)
    evaluations = {e["supplier_id"]: e for e in rfq_result["evaluations"]}

    suppliers = []
    for summary in SUPPLIER_SUMMARIES:
        merged = dict(summary)
        merged["rfq_evaluation"] = evaluations[summary["supplier_id"]]
        merged["rfq_target_unit_price"] = RFQ_2101["target_unit_price"]
        merged["rfq_target_lead_time_days"] = RFQ_2101["target_lead_time_days"]
        suppliers.append(merged)

    return run_procurement_report(METADATA, suppliers), rfq_result


def _by_name(result, name):
    return next(s for s in result["suppliers"] if s["supplier_name"] == name)


def test_rfq_engine_tiers_are_the_authoritative_compliance_result():
    _, rfq_result = _recommendation()
    tiers = {e["supplier_name"]: e["recommendation_tier"] for e in rfq_result["evaluations"]}

    assert tiers["Meridian Alloy Works"] == "Qualified"
    assert tiers["Nordwerk Präzision GmbH"] == "Conditionally Qualified"
    assert tiers["Vellore Rubber & Seals"] == "Non-Compliant"


def test_composite_scores_match_independent_calculation():
    result, _ = _recommendation()

    # 0.35 * scorecard + 0.35 * rfq_component + 0.30 * (100 - risk)
    expected = {
        "Meridian Alloy Works": 0.35 * 88.4 + 0.35 * 100 + 0.30 * 69,
        "Kraków Metal Forming Sp. z o.o.": 0.35 * 84.1 + 0.35 * 100 + 0.30 * 73,
        "Nordwerk Präzision GmbH": 0.35 * 86.7 + 0.35 * 70 + 0.30 * 82,
    }
    for name, score in expected.items():
        assert _by_name(result, name)["synthesis_score"] == pytest.approx(round(score, 3))


def test_award_goes_to_the_compliant_higher_scorecard_supplier():
    result, _ = _recommendation()
    recommendation = result["recommendation"]

    assert recommendation["recommended_winner_name"] == "Meridian Alloy Works"
    assert recommendation["award_type"] == "Sole Supplier Award"
    assert recommendation["scorecard_leader_name"] == "Meridian Alloy Works"
    assert recommendation["compliance_disclosures"] == []
    assert _by_name(result, "Meridian Alloy Works")["scorecard_rank"] == 1

    # Nordwerk's breaches are disclosed on its own record and it is not chosen.
    nordwerk = _by_name(result, "Nordwerk Präzision GmbH")
    assert nordwerk["scorecard_rank"] == 2
    assert nordwerk["rfq_compliance_tier"] == "Conditionally Qualified"
    assert any("lead time" in breach for breach in nordwerk["rfq_breaches"])
    assert any("unit price" in breach for breach in nordwerk["rfq_breaches"])
    assert recommendation["recommended_winner_name"] != "Nordwerk Präzision GmbH"

    # A non-compliant quote is never awardable, even conditionally.
    vellore = _by_name(result, "Vellore Rubber & Seals")
    assert vellore["procurement_decision"] == "Disqualified"


def test_winner_with_breaches_gets_a_conditional_award_and_disclosure():
    result, _ = _recommendation()
    # Remove the compliant bidder so a supplier with variances wins.
    suppliers = [s for s in SUPPLIER_SUMMARIES if s["supplier_id"] != "SUP-101"]
    rfq_result = run_rfq_comparison(RFQ_2101, QUOTES)
    evaluations = {e["supplier_id"]: e for e in rfq_result["evaluations"]}
    merged_suppliers = []
    for summary in suppliers:
        merged = dict(summary)
        merged["rfq_evaluation"] = evaluations[summary["supplier_id"]]
        merged["rfq_target_unit_price"] = RFQ_2101["target_unit_price"]
        merged["rfq_target_lead_time_days"] = RFQ_2101["target_lead_time_days"]
        merged_suppliers.append(merged)

    result = run_procurement_report(METADATA, merged_suppliers)
    recommendation = result["recommendation"]
    winner = next(
        s for s in result["suppliers"]
        if s["supplier_name"] == recommendation["recommended_winner_name"]
    )

    assert recommendation["award_type"] == "Conditional Award"
    assert winner["rfq_breaches"]
    assert recommendation["compliance_disclosures"] == winner["rfq_breaches"]
    assert "Disclosed RFQ variances" in recommendation["executive_summary_text"]
    assert "full RFQ compliance" not in recommendation["executive_summary_text"].lower()
    assert "full compliance" not in recommendation["executive_summary_text"].lower()


def test_lower_scorecard_winner_is_described_by_its_actual_rank():
    suppliers = [
        {
            "supplier_id": "SUP-A",
            "supplier_name": "High Scorecard Co.",
            "scorecard_score": 90.0,
            "overall_risk_score": 20.0,
            "rfq_compliance_tier": "Qualified",
            "rfq_unit_price": 10.0,
            "rfq_total_cost": 250000,
        },
        {
            "supplier_id": "SUP-B",
            "supplier_name": "Lower Scorecard Co.",
            "scorecard_score": 80.0,
            "overall_risk_score": 0.0,
            "rfq_compliance_tier": "Qualified",
            "rfq_unit_price": 10.5,
            "rfq_total_cost": 262500,
        },
    ]

    result = run_procurement_report(METADATA, suppliers)
    recommendation = result["recommendation"]

    # 0.35*80 + 35 + 30 = 93 beats 0.35*90 + 35 + 24 = 90.5.
    assert recommendation["recommended_winner_name"] == "Lower Scorecard Co."
    assert recommendation["scorecard_leader_name"] == "High Scorecard Co."
    assert _by_name(result, "Lower Scorecard Co.")["scorecard_rank"] == 2
    text = recommendation["executive_summary_text"]
    assert "scorecard rank 2 of 2" in text
    assert "High Scorecard Co. has the higher scorecard" in text
    assert "top scorecard rating" not in text.lower()


def test_attached_rfq_evaluation_overrides_an_optimistic_tier():
    suppliers = [
        {
            "supplier_id": "SUP-X",
            "supplier_name": "Optimistic Label Co.",
            "scorecard_score": 80.0,
            "overall_risk_score": 20.0,
            "rfq_unit_price": 21.75,
            "rfq_total_cost": 543750,
            "rfq_lead_time_days": 52,
            "rfq_compliance_tier": "Qualified",  # inconsistent hand-entered label
            "rfq_evaluation": {
                "recommendation_tier": "Conditionally Qualified",
                "flags": {
                    "price_exceeds_target": True,
                    "lead_time_exceeds_target": True,
                },
                "commercial_eval": {"price_variance_pct": 18.21},
                "delivery_eval": {"lead_time_variance_days": 17},
            },
        }
    ]

    result = run_procurement_report(METADATA, suppliers)
    supplier = result["suppliers"][0]

    assert supplier["rfq_compliance_tier"] == "Conditionally Qualified"
    assert supplier["rfq_compliance_basis"] == "rfq_evaluation"
    assert result["recommendation"]["award_type"] == "Conditional Award"


def test_omitted_tier_is_not_treated_as_compliance():
    suppliers = [
        {
            "supplier_id": "SUP-Y",
            "supplier_name": "No Tier Co.",
            "scorecard_score": 90.0,
            "overall_risk_score": 20.0,
        }
    ]

    result = run_procurement_report(METADATA, suppliers)
    supplier = result["suppliers"][0]

    assert supplier["rfq_compliance_tier"] == "Not Evaluated"
    assert supplier["rfq_compliance_basis"] == "not_supplied"
    assert result["recommendation"]["award_type"] == "Conditional Award"
    assert "no full-compliance claim is made" in result["recommendation"]["executive_summary_text"]


def _supplier(name, score, tier, risk, rating):
    return {
        "supplier_id": name,
        "supplier_name": name,
        "scorecard_score": score,
        "rfq_compliance_tier": tier,
        "overall_risk_score": risk,
        "overall_risk_rating": rating,
    }


@pytest.mark.parametrize(
    "tier,risk,rating",
    [("Qualified", 70.0, "Critical"), ("Non-Compliant", 5.0, "Low")],
)
def test_a_disqualified_top_scorer_does_not_block_a_valid_supplier(tier, risk, rating):
    blocked = _supplier("Blocked Co", 100.0, tier, risk, rating)
    valid = _supplier("Valid Co", 72.0, "Conditionally Qualified", 35.0, "Medium")

    result = run_procurement_report(METADATA, [blocked, valid])
    recommendation = result["recommendation"]

    assert recommendation["recommended_winner_name"] == "Valid Co"
    assert recommendation["award_type"] == "Conditional Award"
    assert recommendation["secondary_award_allocation_pct"] == 0.0
    assert "1 of 1 eligible suppliers" in recommendation["executive_summary_text"]
    assert "disqualification of Blocked Co" in recommendation["executive_summary_text"]
    assert [s["procurement_decision"] for s in result["suppliers"]] == [
        "Award Winner",
        "Disqualified",
    ]


def test_all_disqualified_still_means_a_rebid():
    suppliers = [
        _supplier("A", 95.0, "Rejected", 10.0, "Low"),
        _supplier("B", 90.0, "Qualified", 80.0, "Critical"),
    ]
    recommendation = run_procurement_report(METADATA, suppliers)["recommendation"]
    assert recommendation["award_type"] == "Re-Bid Required"
    assert recommendation["recommended_winner_name"] == "None"


@pytest.mark.parametrize(
    "changes,savings,text",
    [
        # 100,000 / 10 = 10,000 units, and each one saves 1.
        ({}, 10_000.0, "$10,000.00 USD"),
        ({"negotiation_target_price": 11.0}, 0.0, "$0.00 USD"),
        ({"rfq_total_cost": 0}, None, "Not available"),
        ({"negotiation_target_price": 0}, None, "Not available"),
    ],
)
def test_projected_savings_cover_the_whole_order(changes, savings, text):
    supplier = {
        **_supplier("Only Co", 90.0, "Qualified", 20.0, "Low"),
        "rfq_unit_price": 10.0,
        "rfq_total_cost": 100_000.0,
        "negotiation_target_price": 9.0,
        **changes,
    }
    report = run_procurement_report({"report_id": "R", "title": "T", "category": "C"}, [supplier])
    assert report["recommendation"]["projected_savings_usd"] == savings
    assert f"| **Projected Savings Target** | {text} |" in report["markdown_content"]
