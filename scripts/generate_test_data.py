"""
generate_test_data.py — deterministic procurement test corpus.

Produces a reproducible set of *explicitly labelled* test fixtures:

    artifacts/verification/sample_documents/*.json    API payloads
    artifacts/verification/sample_documents/*.csv     spreadsheet input
    artifacts/verification/sample_documents/*.pdf     real PDF documents
    artifacts/verification/sample_documents/*.bin     corrupted / scanned fixtures
    artifacts/verification/sample_documents/manifest.json

Design rules
------------
* Deterministic: a fixed random seed, so re-running produces byte-identical
  documents. That is what makes the evidence package reproducible.
* Idempotent: every file is overwritten in place from a fixed filename list.
  Re-running can never append, duplicate or accumulate records.
* Isolated: it only ever writes inside its own output directory, which it marks
  with `MARKER`. `--reset` refuses to delete anything if the marker is absent,
  so it cannot be pointed at user data by accident.
* Never touches: data/sourcewise.db, data/*.json, evaluation_runs, or any file
  outside the output directory.

Every record carries `is_test_data: true` and
`data_source: "sourcewise_test_fixture"`.

Usage
-----
    python scripts/generate_test_data.py
    python scripts/generate_test_data.py --reset
"""

from __future__ import annotations

import csv
import json
import random
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = PROJECT_ROOT / "artifacts" / "verification" / "sample_documents"
MARKER = ".sourcewise_test_fixtures"

SEED = 20261114
FIXTURE_TAG = {
    "is_test_data": True,
    "data_source": "sourcewise_test_fixture",
    "disclaimer": (
        "Synthetic procurement data generated for verification. Not real "
        "suppliers, real quotations, or real financial information."
    ),
}


# ---------------------------------------------------------------------------
# Suppliers — 12 records with deliberately varied quality
# ---------------------------------------------------------------------------

SUPPLIERS: list[dict[str, Any]] = [
    {
        "supplier_id": "SUP-001",
        "supplier_name": "Apex Semiconductor Solutions",
        "country": "Taiwan",
        "region": "East Asia",
        "industry": "Semiconductor manufacturing",
        "years_in_business": 18,
        "annual_revenue_usd": 420_000_000.0,
        "credit_rating": "A",
        "on_time_delivery_pct": 98.5,
        "defect_rate_pct": 0.15,
        "current_utilisation_pct": 82.0,
        "certifications": ["ISO 9001", "ISO 14001", "ISO 27001", "IATF 16949"],
        "regulatory_violations_last_3y": 0,
        "export_control_compliant": True,
        "single_source_risk": False,
        "geographic_risk_score": 2.0,
        "esg_score": 88.0,
        "scores": {"quality": 96, "delivery": 94, "capacity": 86, "financial": 90, "compliance": 95},
        "case_tags": ["high_performer", "normal"],
    },
    {
        "supplier_id": "SUP-002",
        "supplier_name": "Vanguard Precision Components",
        "country": "Germany",
        "region": "Europe",
        "industry": "Precision machining",
        "years_in_business": 24,
        "annual_revenue_usd": 180_000_000.0,
        "credit_rating": "AA",
        "on_time_delivery_pct": 95.0,
        "defect_rate_pct": 0.35,
        "current_utilisation_pct": 74.0,
        "certifications": ["ISO 9001", "ISO 14001", "ISO 45001"],
        "regulatory_violations_last_3y": 0,
        "export_control_compliant": True,
        "single_source_risk": False,
        "geographic_risk_score": 1.5,
        "esg_score": 91.0,
        "scores": {"quality": 93, "delivery": 90, "capacity": 78, "financial": 94, "compliance": 92},
        "case_tags": ["normal", "higher_price"],
    },
    {
        "supplier_id": "SUP-003",
        "supplier_name": "Meridian Components Ltd",
        "country": "Malaysia",
        "region": "Southeast Asia",
        "industry": "Electronics assembly",
        "years_in_business": 9,
        "annual_revenue_usd": 96_000_000.0,
        "credit_rating": "BBB",
        "on_time_delivery_pct": 91.0,
        "defect_rate_pct": 2.1,
        "current_utilisation_pct": 88.0,
        "certifications": ["ISO 9001"],
        "regulatory_violations_last_3y": 1,
        "export_control_compliant": True,
        "single_source_risk": False,
        "geographic_risk_score": 2.5,
        "esg_score": 63.0,
        "scores": {"quality": 76, "delivery": 82, "capacity": 74, "financial": 71, "compliance": 78},
        "case_tags": ["normal", "mid_tier"],
    },
    {
        "supplier_id": "SUP-004",
        "supplier_name": "Orient Eastern Microtech",
        "country": "China",
        "region": "East Asia",
        "industry": "PCB fabrication",
        "years_in_business": 6,
        "annual_revenue_usd": 45_000_000.0,
        "credit_rating": "BB",
        "on_time_delivery_pct": 86.0,
        "defect_rate_pct": 2.8,
        "current_utilisation_pct": 94.0,
        "certifications": ["ISO 9001"],
        "regulatory_violations_last_3y": 2,
        "export_control_compliant": False,
        "single_source_risk": True,
        "geographic_risk_score": 3.8,
        "esg_score": 54.0,
        "scores": {"quality": 62, "delivery": 68, "capacity": 90, "financial": 55, "compliance": 48},
        "case_tags": ["high_risk", "normal"],
    },
    {
        "supplier_id": "SUP-005",
        "supplier_name": "Coastal Logistics Partners",
        "country": "India",
        "region": "South Asia",
        "industry": "Logistics services",
        "years_in_business": 12,
        "annual_revenue_usd": 62_000_000.0,
        "credit_rating": "BBB",
        "on_time_delivery_pct": 74.0,
        "defect_rate_pct": 3.4,
        "current_utilisation_pct": 96.0,
        "certifications": ["ISO 9001", "ISO 45001"],
        "regulatory_violations_last_3y": 1,
        "export_control_compliant": True,
        "single_source_risk": False,
        "geographic_risk_score": 3.0,
        "esg_score": 58.0,
        "scores": {"quality": 58, "delivery": 52, "capacity": 62, "financial": 66, "compliance": 70},
        "case_tags": ["delayed_delivery", "normal"],
    },
    {
        "supplier_id": "SUP-006",
        "supplier_name": "Northwind Tooling Co.",
        "country": "United States",
        "region": "North America",
        "industry": "Industrial tooling",
        "years_in_business": 31,
        "annual_revenue_usd": 240_000_000.0,
        "credit_rating": "A+",
        "on_time_delivery_pct": 93.0,
        "defect_rate_pct": 0.6,
        "current_utilisation_pct": 68.0,
        "certifications": ["ISO 9001", "ISO 14001", "AS9100"],
        "regulatory_violations_last_3y": 0,
        "export_control_compliant": True,
        "single_source_risk": False,
        "geographic_risk_score": 1.2,
        "esg_score": 79.0,
        "scores": {"quality": 90, "delivery": 86, "capacity": 72, "financial": 92, "compliance": 90},
        "case_tags": ["expensive_quote", "normal"],
    },
    {
        "supplier_id": "SUP-007",
        "supplier_name": "Sierra Eco Packaging",
        "country": "Mexico",
        "region": "Latin America",
        "industry": "Sustainable packaging",
        "years_in_business": 7,
        "annual_revenue_usd": 28_000_000.0,
        "credit_rating": "B",
        "on_time_delivery_pct": 89.0,
        "defect_rate_pct": 1.6,
        "current_utilisation_pct": 71.0,
        "certifications": [],
        "regulatory_violations_last_3y": 0,
        "export_control_compliant": True,
        "single_source_risk": False,
        "geographic_risk_score": 3.2,
        "esg_score": 83.0,
        "scores": {"quality": 72, "delivery": 78, "capacity": 66, "financial": 52, "compliance": 40},
        "case_tags": ["missing_certifications", "normal"],
    },
    {
        "supplier_id": "SUP-008",
        "supplier_name": "Baltic Alloy Works",
        "country": "Poland",
        "region": "Europe",
        "industry": "Metal alloys",
        "years_in_business": 15,
        "annual_revenue_usd": 54_000_000.0,
        "credit_rating": "NR",
        "on_time_delivery_pct": 90.0,
        "defect_rate_pct": 1.2,
        "current_utilisation_pct": 80.0,
        "certifications": ["ISO 9001"],
        # Deliberately incomplete: no ESG score, no geographic risk, no export flag.
        "case_tags": ["missing_information", "incomplete_record"],
    },
    {
        "supplier_id": "SUP-009",
        "supplier_name": "Sunrise Circuit Systems",
        "country": "Vietnam",
        "region": "Southeast Asia",
        "industry": "Electronics manufacturing services",
        "years_in_business": 11,
        "annual_revenue_usd": 118_000_000.0,
        # Conflicting pair: a top-tier credit rating with a very poor delivery record,
        # and a self-declared compliance score that contradicts its certifications.
        "credit_rating": "AA",
        "on_time_delivery_pct": 61.0,
        "defect_rate_pct": 4.9,
        "current_utilisation_pct": 99.0,
        "certifications": ["ISO 9001"],
        "regulatory_violations_last_3y": 3,
        "export_control_compliant": False,
        "single_source_risk": True,
        "geographic_risk_score": 3.4,
        "esg_score": 44.0,
        "self_declared_compliance": 95,
        "scores": {"quality": 88, "delivery": 40, "capacity": 55, "financial": 85, "compliance": 95},
        "case_tags": ["conflicting_data", "normal"],
    },
    {
        "supplier_id": "SUP-010",
        "supplier_name": "Kestrel Optics GmbH",
        "country": "Germany",
        "region": "Europe",
        "industry": "Precision optics",
        "years_in_business": 41,
        "annual_revenue_usd": 310_000_000.0,
        "credit_rating": "AAA",
        "on_time_delivery_pct": 97.2,
        "defect_rate_pct": 0.2,
        "current_utilisation_pct": 63.0,
        "certifications": ["ISO 9001", "ISO 14001", "ISO 27001", "ISO 45001"],
        "regulatory_violations_last_3y": 0,
        "export_control_compliant": True,
        "single_source_risk": False,
        "geographic_risk_score": 1.1,
        "esg_score": 94.0,
        "scores": {"quality": 97, "delivery": 95, "capacity": 70, "financial": 96, "compliance": 96},
        "case_tags": ["high_performer", "normal"],
    },
    {
        "supplier_id": "SUP-011",
        "supplier_name": "Atlas Raw Materials",
        "country": "South Africa",
        "region": "Africa",
        "industry": "Raw material extraction",
        "years_in_business": 22,
        "annual_revenue_usd": 205_000_000.0,
        "credit_rating": "BBB-",
        "on_time_delivery_pct": 84.0,
        "defect_rate_pct": 2.4,
        "current_utilisation_pct": 91.0,
        "certifications": ["ISO 9001", "ISO 14001"],
        "regulatory_violations_last_3y": 2,
        "export_control_compliant": True,
        "single_source_risk": True,
        "geographic_risk_score": 4.4,
        "esg_score": 51.0,
        "scores": {"quality": 70, "delivery": 66, "capacity": 84, "financial": 68, "compliance": 62},
        "case_tags": ["high_risk", "single_source"],
    },
    {
        "supplier_id": "SUP-012",
        "supplier_name": "Nimbus Component Distribution",
        "country": "Singapore",
        "region": "Southeast Asia",
        "industry": "Electronic component distribution",
        "years_in_business": 5,
        "annual_revenue_usd": 19_000_000.0,
        "credit_rating": "BB+",
        "on_time_delivery_pct": 92.5,
        "defect_rate_pct": 1.1,
        "current_utilisation_pct": 58.0,
        "certifications": ["ISO 9001"],
        "regulatory_violations_last_3y": 0,
        "export_control_compliant": True,
        "single_source_risk": False,
        "geographic_risk_score": 1.8,
        "esg_score": 71.0,
        "scores": {"quality": 80, "delivery": 84, "capacity": 60, "financial": 63, "compliance": 74},
        "case_tags": ["normal", "small_supplier"],
    },
]

# Fields the workflow genuinely needs; used to build the incomplete-record case.
OPTIONAL_RISK_FIELDS = (
    "esg_score",
    "geographic_risk_score",
    "export_control_compliant",
    "regulatory_violations_last_3y",
)


def with_tag(record: dict[str, Any]) -> dict[str, Any]:
    merged = dict(record)
    merged.update(FIXTURE_TAG)
    return merged


# ---------------------------------------------------------------------------
# RFQs and quotations
# ---------------------------------------------------------------------------

RFQS: list[dict[str, Any]] = [
    {
        "rfq_id": "RFQ-1001",
        "title": "Industrial microcontroller sourcing",
        "buyer_name": "Meridian Industrial Group",
        "target_unit_price": 42.5,
        "target_lead_time_days": 21,
        "target_payment_terms_days": 60,
        "required_incoterms": "DDP",
        "required_quantity": 25_000,
        "currency": "USD",
        "required_certifications": ["ISO 9001", "IATF 16949"],
        "case_tags": ["normal"],
    },
    {
        "rfq_id": "RFQ-1002",
        "title": "Recycled packaging for retail rollout",
        "buyer_name": "Northline Retail",
        "target_unit_price": 3.2,
        "target_lead_time_days": 30,
        "target_payment_terms_days": 45,
        "required_incoterms": "FOB",
        "required_quantity": 100_000,
        "currency": "USD",
        "required_certifications": ["ISO 14001"],
        "case_tags": ["normal", "missing_certifications"],
    },
    {
        "rfq_id": "RFQ-1003",
        "title": "Precision bearing supply, 5-year framework",
        "buyer_name": "Helvet Manufacturing",
        "target_unit_price": 120.0,
        "target_lead_time_days": 35,
        "target_payment_terms_days": 30,
        "required_incoterms": "EXW",
        "required_quantity": 5_000,
        "currency": "EUR",
        "required_certifications": ["ISO 9001", "ISO 27001"],
        "case_tags": ["normal", "expensive_quote"],
    },
]

QUOTES: list[dict[str, Any]] = [
    # RFQ-1001
    {
        "quote_id": "Q-1001-A", "rfq_id": "RFQ-1001",
        "supplier_id": "SUP-001", "supplier_name": "Apex Semiconductor Solutions",
        "unit_price": 40.0, "total_price": 1_000_000.0, "moq": 5_000,
        "lead_time_days": 18, "incoterms": "DDP", "payment_terms_days": 60,
        "currency": "USD", "certifications_provided": ["ISO 9001", "IATF 16949"],
        "defect_rate_pct": 0.15, "case_tags": ["normal", "best_value"],
    },
    {
        "quote_id": "Q-1001-B", "rfq_id": "RFQ-1001",
        "supplier_id": "SUP-004", "supplier_name": "Orient Eastern Microtech",
        "unit_price": 36.8, "total_price": 920_000.0, "moq": 10_000,
        "lead_time_days": 34, "incoterms": "FOB", "payment_terms_days": 30,
        "currency": "USD", "certifications_provided": ["ISO 9001"],
        "defect_rate_pct": 2.8, "case_tags": ["cheapest_but_risky", "delayed_delivery"],
    },
    {
        "quote_id": "Q-1001-C", "rfq_id": "RFQ-1001",
        "supplier_id": "SUP-002", "supplier_name": "Vanguard Precision Components",
        "unit_price": 47.9, "total_price": 1_197_500.0, "moq": 25_000,
        "lead_time_days": 20, "incoterms": "DDP", "payment_terms_days": 60,
        "currency": "USD", "certifications_provided": ["ISO 9001", "ISO 14001"],
        "defect_rate_pct": 0.35, "case_tags": ["expensive_quote"],
    },
    # RFQ-1002
    {
        "quote_id": "Q-1002-A", "rfq_id": "RFQ-1002",
        "supplier_id": "SUP-007", "supplier_name": "Sierra Eco Packaging",
        "unit_price": 3.05, "total_price": 305_000.0, "moq": 50_000,
        "lead_time_days": 38, "incoterms": "FOB", "payment_terms_days": 45,
        "currency": "USD", "certifications_provided": [],
        "defect_rate_pct": 1.6, "case_tags": ["missing_certifications"],
    },
    {
        "quote_id": "Q-1002-B", "rfq_id": "RFQ-1002",
        "supplier_id": "SUP-012", "supplier_name": "Nimbus Component Distribution",
        "unit_price": 3.45, "total_price": 345_000.0, "moq": 20_000,
        "lead_time_days": 26, "incoterms": "FOB", "payment_terms_days": 45,
        "currency": "USD", "certifications_provided": ["ISO 9001"],
        "defect_rate_pct": 1.1, "case_tags": ["normal"],
    },
    {
        "quote_id": "Q-1002-C", "rfq_id": "RFQ-1002",
        "supplier_id": "SUP-005", "supplier_name": "Coastal Logistics Partners",
        "unit_price": 2.98, "total_price": 298_000.0, "moq": 100_000,
        "lead_time_days": 52, "incoterms": "EXW", "payment_terms_days": 30,
        "currency": "USD", "certifications_provided": ["ISO 9001"],
        "defect_rate_pct": 3.4, "case_tags": ["delayed_delivery", "cheapest_but_risky"],
    },
    # RFQ-1003
    {
        "quote_id": "Q-1003-A", "rfq_id": "RFQ-1003",
        "supplier_id": "SUP-002", "supplier_name": "Vanguard Precision Components",
        "unit_price": 118.0, "total_price": 590_000.0, "moq": 1_000,
        "lead_time_days": 35, "incoterms": "EXW", "payment_terms_days": 30,
        "currency": "EUR", "certifications_provided": ["ISO 9001", "ISO 27001"],
        "defect_rate_pct": 0.35, "case_tags": ["normal", "best_value"],
    },
    {
        "quote_id": "Q-1003-B", "rfq_id": "RFQ-1003",
        "supplier_id": "SUP-006", "supplier_name": "Northwind Tooling Co.",
        "unit_price": 149.0, "total_price": 745_000.0, "moq": 2_500,
        "lead_time_days": 24, "incoterms": "EXW", "payment_terms_days": 45,
        "currency": "EUR", "certifications_provided": ["ISO 9001", "AS9100"],
        "defect_rate_pct": 0.6, "case_tags": ["expensive_quote"],
    },
    {
        "quote_id": "Q-1003-C", "rfq_id": "RFQ-1003",
        "supplier_id": "SUP-011", "supplier_name": "Atlas Raw Materials",
        "unit_price": 131.0, "total_price": 655_000.0, "moq": 5_000,
        "lead_time_days": 48, "incoterms": "FOB", "payment_terms_days": 30,
        "currency": "EUR", "certifications_provided": ["ISO 9001"],
        "defect_rate_pct": 2.4, "case_tags": ["delayed_delivery", "single_source"],
    },
]


# ---------------------------------------------------------------------------
# Risk profiles, negotiation scenarios, proposal input
# ---------------------------------------------------------------------------

RISK_PROFILES: list[dict[str, Any]] = [
    {
        "supplier_id": s["supplier_id"],
        "supplier_name": s["supplier_name"],
        "country": s["country"],
        "credit_rating": s.get("credit_rating", "NR"),
        "years_in_business": s.get("years_in_business", 5),
        "annual_revenue_usd": s.get("annual_revenue_usd", 10_000_000.0),
        "on_time_delivery_pct": s.get("on_time_delivery_pct", 90.0),
        "defect_rate_pct": s.get("defect_rate_pct", 2.0),
        "capacity_utilisation_pct": s.get("current_utilisation_pct", 75.0),
        "single_source": s.get("single_source_risk", False),
        "geographic_risk_score": s.get("geographic_risk_score", 3.0),
        "geopolitical_index": s.get("geographic_risk_score", 3.0),
        "esg_score": s.get("esg_score", 65.0),
        "regulatory_violations_3y": s.get("regulatory_violations_last_3y", 0),
        "has_cyber_cert": "ISO 27001" in (s.get("certifications") or []),
        "has_bcp_plan": s.get("years_in_business", 0) >= 10,
        "natural_disaster_exposure_score": min(5.0, s.get("geographic_risk_score", 3.0)),
        "case_tags": s.get("case_tags", []),
    }
    for s in SUPPLIERS
]

NEGOTIATION_SCENARIOS: list[dict[str, Any]] = [
    {
        "supplier_id": "SUP-001", "supplier_name": "Apex Semiconductor Solutions",
        "quoted_unit_price": 42.5, "benchmark_unit_price": 38.0,
        "annual_volume": 120_000, "total_contract_value": 5_100_000.0,
        "supplier_score": 92.0, "quality_score": 96.0, "delivery_score": 94.0,
        "market_structure": "oligopoly", "switching_cost_level": "high",
        "has_alternative_supplier": True, "alternative_unit_price": 40.1,
        "current_payment_terms_days": 30, "target_payment_terms_days": 60,
        "case_tags": ["buyer_leverage"],
    },
    {
        "supplier_id": "SUP-004", "supplier_name": "Orient Eastern Microtech",
        "quoted_unit_price": 36.8, "benchmark_unit_price": 38.0,
        "annual_volume": 120_000, "total_contract_value": 4_416_000.0,
        "supplier_score": 54.0, "quality_score": 62.0, "delivery_score": 68.0,
        "market_structure": "competitive", "switching_cost_level": "low",
        "has_alternative_supplier": True, "alternative_unit_price": 40.0,
        "current_payment_terms_days": 30, "target_payment_terms_days": 45,
        "case_tags": ["supplier_under_pressure"],
    },
    {
        "supplier_id": "SUP-011", "supplier_name": "Atlas Raw Materials",
        "quoted_unit_price": 131.0, "benchmark_unit_price": 120.0,
        "annual_volume": 5_000, "total_contract_value": 655_000.0,
        "supplier_score": 68.0, "quality_score": 70.0, "delivery_score": 66.0,
        "market_structure": "monopoly", "switching_cost_level": "high",
        # Single source with no credible alternative: BATNA is weak on purpose.
        "has_alternative_supplier": False, "alternative_unit_price": 0.0,
        "current_payment_terms_days": 30, "target_payment_terms_days": 30,
        "case_tags": ["weak_batna", "single_source"],
    },
    {
        "supplier_id": "SUP-010", "supplier_name": "Kestrel Optics GmbH",
        "quoted_unit_price": 88.0, "benchmark_unit_price": 86.5,
        "annual_volume": 40_000, "total_contract_value": 3_520_000.0,
        "supplier_score": 96.0, "quality_score": 97.0, "delivery_score": 95.0,
        "market_structure": "competitive", "switching_cost_level": "medium",
        "has_alternative_supplier": True, "alternative_unit_price": 91.0,
        "current_payment_terms_days": 45, "target_payment_terms_days": 60,
        "case_tags": ["low_headroom"],
    },
]


def build_proposal_input() -> dict[str, Any]:
    """Consolidated summaries, as the Recommendation Agent expects them."""
    rows = []
    for supplier_id, price, lead, risk, tier, leverage in [
        ("SUP-001", 40.0, 18, 24.0, "Low", "buyer"),
        ("SUP-002", 47.9, 20, 31.0, "Medium", "balanced"),
        ("SUP-004", 36.8, 34, 68.0, "High", "buyer"),
    ]:
        s = next(x for x in SUPPLIERS if x["supplier_id"] == supplier_id)
        rows.append(
            {
                "supplier_id": s["supplier_id"],
                "supplier_name": s["supplier_name"],
                "country": s["country"],
                "years_in_business": s["years_in_business"],
                "annual_revenue_usd": s["annual_revenue_usd"],
                "credit_rating": s["credit_rating"],
                "scorecard_score": sum(s["scores"].values()) / len(s["scores"]),
                "scorecard_label": "Preferred" if tier == "Low" else "Acceptable",
                "rfq_unit_price": price,
                "rfq_total_cost": price * 25_000,
                "rfq_lead_time_days": lead,
                "rfq_compliance_tier": "Qualified" if supplier_id != "SUP-004" else "Conditionally Qualified",
                "overall_risk_score": risk,
                "overall_risk_rating": tier,
                "max_risk_severity": "Critical" if tier == "High" else "Medium",
                "negotiation_target_price": round(price * 0.92, 2),
                "negotiation_walk_away": round(price * 1.04, 2),
                "net_leverage": leverage,
                "kraljic_quadrant": "Strategic" if supplier_id == "SUP-001" else "Leverage",
                "strengths": ["Verified capacity", "Documented quality system"][: 2 if tier == "Low" else 1],
                "weaknesses": ["Geographic concentration"] if tier != "High" else [
                    "Self-declared compliance contradicts audit history",
                    "Delivery record below target",
                ],
            }
        )
    return with_tag(
        {
            "metadata": {
                "report_id": "PR-TEST-2026-001",
                "title": "Microcontroller Sourcing — Verification Scenario",
                "category": "critical_components",
                "author": "SourceWise verification fixture",
                "created_date": "2026-11-14",
                "version": "1.0",
            },
            "suppliers": rows,
        }
    )


# ---------------------------------------------------------------------------
# Minimal PDF writer (no third-party dependency)
# ---------------------------------------------------------------------------

def _pdf_escape(text: str) -> str:
    return text.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")


def write_pdf(path: Path, lines: list[str], *, graphic_only: bool = False) -> None:
    """Write a small, valid single-page PDF containing `lines`.

    When ``graphic_only`` is set the page carries no text operators at all,
    which produces a document with no text layer — the honest stand-in for a
    scanned page, since OCR is not implemented.
    """
    if graphic_only:
        content = b"0.85 0.85 0.85 rg\n40 640 515 200 re f\n0.4 0.4 0.4 RG\n40 640 515 200 re S\n"
    else:
        ops = ["BT", "/F1 10 Tf", "40 810 Td", "14 TL"]
        for line in lines:
            ops.append(f"({_pdf_escape(line)}) Tj")
            ops.append("T*")
        ops.append("ET")
        content = "\n".join(ops).encode("latin-1", "replace")

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]

    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for index, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{index} 0 obj\n".encode() + body + b"\nendobj\n"

    xref_at = len(out)
    count = len(objects) + 1
    out += f"xref\n0 {count}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {count} /Root 1 0 R >>\n"
        f"startxref\n{xref_at}\n%%EOF\n"
    ).encode()

    path.write_bytes(out)


def supplier_pdf_lines(supplier: dict[str, Any]) -> list[str]:
    """Key: Value layout the backend document parser understands."""
    lines = [
        "# SourceWise TEST DOCUMENT — synthetic supplier profile",
        "# Not a real supplier. Generated for verification.",
        "",
        f"Supplier ID: {supplier['supplier_id']}",
        f"Supplier Name: {supplier['supplier_name']}",
        f"Country: {supplier.get('country', '')}",
        f"Region: {supplier.get('region', '')}",
        f"Industry: {supplier.get('industry', '')}",
        f"Years In Business: {supplier.get('years_in_business', '')}",
        f"Annual Revenue USD: {supplier.get('annual_revenue_usd', '')}",
        f"Credit Rating: {supplier.get('credit_rating', '')}",
    ]
    if "on_time_delivery_pct" in supplier:
        lines.append(f"On Time Delivery Pct: {supplier['on_time_delivery_pct']}")
    if "defect_rate_pct" in supplier:
        lines.append(f"Defect Rate Pct: {supplier['defect_rate_pct']}")
    if "current_utilisation_pct" in supplier:
        lines.append(f"Current Utilisation Pct: {supplier['current_utilisation_pct']}")
    certs = supplier.get("certifications")
    if certs is not None:
        lines.append(f"Certifications: {', '.join(certs) if certs else 'None'}")
    if "regulatory_violations_last_3y" in supplier:
        lines.append(f"Regulatory Violations Last 3y: {supplier['regulatory_violations_last_3y']}")
    if "export_control_compliant" in supplier:
        lines.append(f"Export Control Compliant: {supplier['export_control_compliant']}")
    if "single_source_risk" in supplier:
        lines.append(f"Single Source Risk: {supplier['single_source_risk']}")
    if "geographic_risk_score" in supplier:
        lines.append(f"Geographic Risk Score: {supplier['geographic_risk_score']}")
    if "esg_score" in supplier:
        lines.append(f"ESG Score: {supplier['esg_score']}")
    return lines


def rfq_pdf_lines(rfq: dict[str, Any]) -> list[str]:
    return [
        "# SourceWise TEST DOCUMENT — synthetic RFQ",
        "# Not a real request for quotation. Generated for verification.",
        "",
        f"RFQ ID: {rfq['rfq_id']}",
        f"Title: {rfq['title']}",
        f"Buyer Name: {rfq['buyer_name']}",
        f"Required Quantity: {rfq['required_quantity']}",
        f"Target Unit Price: {rfq['target_unit_price']}",
        f"Target Lead Time Days: {rfq['target_lead_time_days']}",
        f"Target Payment Terms Days: {rfq['target_payment_terms_days']}",
        f"Required Incoterms: {rfq['required_incoterms']}",
        f"Currency: {rfq['currency']}",
        f"Required Certifications: {', '.join(rfq['required_certifications'])}",
        "",
        "Evaluation criteria: commercial 35%, technical 25%, delivery 20%,",
        "quality 15%, risk 5%.",
    ]


def quotes_pdf_lines(quotes: list[dict[str, Any]]) -> list[str]:
    """Multi-record layout: a #COLUMNS header plus pipe-delimited rows."""
    columns = [
        "quote_id", "supplier_id", "supplier_name", "unit_price", "total_price",
        "moq", "lead_time_days", "incoterms", "payment_terms_days", "currency",
    ]
    lines = [
        "# SourceWise TEST DOCUMENT — synthetic supplier quotations",
        "# Not real quotations. Generated for verification.",
        "",
        "#COLUMNS: " + ",".join(columns),
    ]
    for quote in quotes:
        lines.append(
            "Quote: " + " | ".join(str(quote[c]) for c in columns)
        )
    return lines


def proposal_pdf_lines(proposal: dict[str, Any]) -> list[str]:
    meta = proposal["metadata"]
    columns = [
        "supplier_id", "supplier_name", "country", "scorecard_score",
        "rfq_unit_price", "rfq_lead_time_days", "overall_risk_score",
        "negotiation_target_price", "net_leverage",
    ]
    lines = [
        "# SourceWise TEST DOCUMENT — synthetic procurement proposal",
        "# Not a real proposal. Generated for verification.",
        "",
        f"Report ID: {meta['report_id']}",
        f"Title: {meta['title']}",
        f"Category: {meta['category']}",
        f"Author: {meta['author']}",
        f"Version: {meta['version']}",
        "",
        "#COLUMNS: " + ",".join(columns),
    ]
    for row in proposal["suppliers"]:
        lines.append("Supplier: " + " | ".join(str(row[c]) for c in columns))
    return lines


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

def edge_cases() -> list[dict[str, Any]]:
    return [
        {
            "case_id": "EC-01", "name": "high_performing_supplier",
            "input": "suppliers_sup-001.json / supplier_SUP-001.pdf",
            "expectation": "High composite score, Low risk flags, top recommendation tier.",
        },
        {
            "case_id": "EC-02", "name": "high_risk_supplier",
            "input": "suppliers_sup-004.json / supplier_SUP-004_high_risk.pdf",
            "expectation": "Elevated risk score and High/Critical severity in risk assessment.",
        },
        {
            "case_id": "EC-03", "name": "missing_supplier_information",
            "input": "suppliers_sup-008_incomplete.json",
            "expectation": "Workflow still returns a payload; incomplete fields defaulted and reported.",
        },
        {
            "case_id": "EC-04", "name": "conflicting_supplier_data",
            "input": "suppliers_sup-009_conflicting.json",
            "expectation": "AA credit rating alongside a 61% delivery record is not silently reconciled.",
        },
        {
            "case_id": "EC-05", "name": "expensive_quotation",
            "input": "quotes.json Q-1001-C, Q-1003-B",
            "expectation": "Ranked below cheaper compliant quotes on commercial score.",
        },
        {
            "case_id": "EC-06", "name": "delayed_delivery",
            "input": "quotes.json Q-1002-C (52 days vs 30 target)",
            "expectation": "Delivery score penalised; not selected as best overall.",
        },
        {
            "case_id": "EC-07", "name": "missing_certifications",
            "input": "quotes.json Q-1002-A (no certifications)",
            "expectation": "Compliance gap recorded rather than assumed compliant.",
        },
        {
            "case_id": "EC-08", "name": "insufficient_supplier_options",
            "input": "suppliers_sup-011_only.json (single supplier)",
            "expectation": "Comparison with one supplier still returns a ranking of one.",
        },
        {
            "case_id": "EC-09", "name": "invalid_incomplete_input",
            "input": "invalid_empty_suppliers.json, invalid_supplier_types.json",
            "expectation": "HTTP 422 with field-level detail; no workflow execution.",
        },
        {
            "case_id": "EC-10", "name": "corrupted_document",
            "input": "corrupted.pdf, truncated.pdf",
            "expectation": "HTTP 422 with a clear message; no crash, no fabricated extraction.",
        },
        {
            "case_id": "EC-11", "name": "scanned_pdf_no_text_layer",
            "input": "quote_scanned_no_text.pdf",
            "expectation": "HTTP 422 stating no text layer was found (OCR not implemented).",
        },
    ]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def reset() -> int:
    if not (OUT_DIR / MARKER).exists():
        print(
            f"Refusing to reset: {OUT_DIR} has no {MARKER} marker, so it was not "
            "created by this script. No files were deleted."
        )
        return 1
    removed = 0
    for path in sorted(OUT_DIR.iterdir()):
        if path.is_file():
            path.unlink()
            removed += 1
    print(f"Removed {removed} fixture files from {OUT_DIR}")
    return 0


def write_json(name: str, payload: Any) -> None:
    (OUT_DIR / name).write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def main() -> int:
    rng = random.Random(SEED)  # fixed seed: output is reproducible
    _ = rng

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / MARKER).write_text(
        "Created by scripts/generate_test_data.py — safe to delete with --reset.\n",
        encoding="utf-8",
    )

    tagged_suppliers = [with_tag(s) for s in SUPPLIERS]

    # --- JSON payloads ----------------------------------------------------
    write_json("suppliers_all.json", tagged_suppliers)
    write_json("quotes_all.json", [with_tag(q) for q in QUOTES])
    write_json("rfqs_all.json", [with_tag(r) for r in RFQS])
    write_json("risk_profiles_all.json", [with_tag(r) for r in RISK_PROFILES])
    write_json("negotiation_scenarios_all.json", [with_tag(n) for n in NEGOTIATION_SCENARIOS])
    proposal = build_proposal_input()
    write_json("proposal_input.json", proposal)

    # Per-case slices, so each edge case is independently reproducible.
    by_id = {s["supplier_id"]: s for s in SUPPLIERS}
    write_json("suppliers_sup-001.json", with_tag(by_id["SUP-001"]))
    write_json("suppliers_sup-004_high_risk.json", with_tag(by_id["SUP-004"]))
    write_json("suppliers_sup-009_conflicting.json", with_tag(by_id["SUP-009"]))
    write_json("suppliers_sup-011_only.json", [with_tag(by_id["SUP-011"])])

    incomplete = {
        k: v for k, v in by_id["SUP-008"].items() if k not in OPTIONAL_RISK_FIELDS
    }
    incomplete.pop("scores", None)
    write_json("suppliers_sup-008_incomplete.json", with_tag(incomplete))

    write_json("invalid_empty_suppliers.json", {"suppliers": []})
    write_json(
        "invalid_supplier_types.json",
        {"suppliers": [{"supplier_id": 12345, "supplier_name": None}]},
    )

    # --- CSV --------------------------------------------------------------
    csv_fields = [
        "supplier_id", "supplier_name", "country", "region", "industry",
        "years_in_business", "annual_revenue_usd", "credit_rating",
        "on_time_delivery_pct", "defect_rate_pct", "current_utilisation_pct",
        "certifications", "esg_score",
    ]
    with (OUT_DIR / "suppliers.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=csv_fields, extrasaction="ignore")
        writer.writeheader()
        for supplier in SUPPLIERS:
            row = {k: supplier.get(k, "") for k in csv_fields}
            row["certifications"] = ";".join(supplier.get("certifications") or [])
            writer.writerow(row)

    # Quotation CSV mirrors the PDF table layout.
    quote_fields = [
        "quote_id", "rfq_id", "supplier_id", "supplier_name", "unit_price",
        "total_price", "moq", "lead_time_days", "incoterms",
        "payment_terms_days", "currency",
    ]
    with (OUT_DIR / "quotes.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=quote_fields, extrasaction="ignore")
        writer.writeheader()
        for quote in QUOTES:
            writer.writerow({k: quote.get(k, "") for k in quote_fields})

    # --- PDFs -------------------------------------------------------------
    write_pdf(OUT_DIR / "supplier_SUP-001.pdf", supplier_pdf_lines(by_id["SUP-001"]))
    write_pdf(OUT_DIR / "supplier_SUP-004_high_risk.pdf", supplier_pdf_lines(by_id["SUP-004"]))
    write_pdf(OUT_DIR / "supplier_SUP-008_incomplete.pdf", supplier_pdf_lines(by_id["SUP-008"]))
    write_pdf(OUT_DIR / "rfq_RFQ-1001.pdf", rfq_pdf_lines(RFQS[0]))
    write_pdf(OUT_DIR / "quotes_RFQ-1001.pdf", quotes_pdf_lines(QUOTES[:3]))
    write_pdf(OUT_DIR / "proposal_PR-TEST-2026-001.pdf", proposal_pdf_lines(proposal))

    # --- Negative fixtures ------------------------------------------------
    (OUT_DIR / "corrupted.pdf").write_bytes(
        b"%PDF-1.4\nthis is not a pdf body\x00\xff\xfe garbage\n%%EOF\n"
    )
    valid = (OUT_DIR / "supplier_SUP-001.pdf").read_bytes()
    (OUT_DIR / "truncated.pdf").write_bytes(valid[: len(valid) // 3])
    write_pdf(OUT_DIR / "quote_scanned_no_text.pdf", [], graphic_only=True)

    # --- Manifest ---------------------------------------------------------
    documents = sorted(p.name for p in OUT_DIR.iterdir() if p.is_file() and p.name != "manifest.json")
    manifest = {
        **FIXTURE_TAG,
        "seed": SEED,
        "generated_by": "scripts/generate_test_data.py",
        "supplier_ids": [s["supplier_id"] for s in SUPPLIERS],
        "counts": {
            "suppliers": len(SUPPLIERS),
            "rfqs": len(RFQS),
            "quotes": len(QUOTES),
            "risk_profiles": len(RISK_PROFILES),
            "negotiation_scenarios": len(NEGOTIATION_SCENARIOS),
            "proposal_suppliers": len(proposal["suppliers"]),
            "documents": len(documents),
        },
        "documents": documents,
        "edge_cases": edge_cases(),
        "pdf_note": (
            "PDFs are generated with a minimal built-in writer and contain a real "
            "text layer. quote_scanned_no_text.pdf deliberately has none; OCR is "
            "not implemented, so it is used to verify the error path."
        ),
    }
    write_json("manifest.json", manifest)

    print(f"Wrote {len(documents)} files to {OUT_DIR}")
    print(
        f"  suppliers={len(SUPPLIERS)} rfqs={len(RFQS)} quotes={len(QUOTES)} "
        f"risk_profiles={len(RISK_PROFILES)} negotiation_scenarios={len(NEGOTIATION_SCENARIOS)}"
    )
    return 0


if __name__ == "__main__":
    if "--reset" in sys.argv:
        raise SystemExit(reset())
    raise SystemExit(main())
