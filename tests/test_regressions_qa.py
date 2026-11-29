"""Regression tests for defects found during production QA.

Each test pins a behaviour that was silently wrong in the deployed build:

1. RFQ quantity was read from ``required_quantity`` only, so documents using
   ``quantity`` (every dataset the app ships) were scored against 1,000 units.
2. Supplier comparison received suppliers without pre-computed ``scores`` and
   ranked all of them 0.0 / "Do Not Approve" without an error.
3. A supplier evaluation carrying a caller-supplied ``scores`` block produced a
   scorecard that disagreed with the profile it was returned beside.
4. JSON documents wrapping their records (``{"quotes": [...]}``) extracted as a
   single nested record.
5. A ragged or badly quoted CSV was accepted as valid records with no warning.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

import backend.documents as documents
from agents.rfq_agent import run_rfq_comparison
from agents.supplier_agent import (
    run_combined_supplier_evaluation,
    run_supplier_comparison,
)
from backend.main import app
from conftest import SAMPLE_QUOTES, SAMPLE_SUPPLIER

RFQ_WITH_QUANTITY = {
    "rfq_id": "RFQ-QA-1",
    "title": "Brackets",
    "target_unit_price": 18.40,
    "target_lead_time_days": 35,
    "target_payment_terms_days": 45,
    "required_incoterms": "DDP",
    "quantity": 25_000,
    "required_certifications": ["ISO 9001"],
}

QUOTES = [
    {
        "quote_id": "Q-QA-1",
        "supplier_id": "SUP-101",
        "supplier_name": "Meridian Alloy Works",
        "unit_price": 18.10,
        "moq": 5_000,
        "lead_time_days": 34,
        "payment_terms_days": 45,
        "incoterms": "DDP",
        "technical_compliance_pct": 97.0,
        "commercial_compliance_pct": 96.0,
        "certifications_provided": ["ISO 9001"],
    }
]

SUPPLIER_WITHOUT_SCORES = {
    key: value for key, value in SAMPLE_SUPPLIER.items() if key != "scores"
}


# 1 — RFQ quantity ----------------------------------------------------------

def test_rfq_uses_quantity_field_for_total_cost() -> None:
    result = run_rfq_comparison(RFQ_WITH_QUANTITY, QUOTES)
    evaluation = result["evaluations"][0]
    assert evaluation["commercial_eval"]["total_cost"] == pytest.approx(18.10 * 25_000)
    # 5,000-unit MOQ is well inside a 25,000-unit requirement.
    assert evaluation["commercial_eval"]["moq_compliance"] is True
    assert evaluation["flags"]["moq_exceeds_requirement"] is False


def test_rfq_without_any_quantity_is_rejected_by_the_api() -> None:
    payload = {
        "rfq_data": {k: v for k, v in RFQ_WITH_QUANTITY.items() if k != "quantity"},
        "quotes": QUOTES,
    }
    response = TestClient(app).post("/api/rfq-analysis", json=payload)
    assert response.status_code == 422
    assert "quantity" in response.json()["detail"].lower()


# 2 — comparison without pre-computed scores -------------------------------

def test_comparison_scores_suppliers_from_raw_metrics() -> None:
    report = run_supplier_comparison(
        [SUPPLIER_WITHOUT_SCORES, {**SUPPLIER_WITHOUT_SCORES, "supplier_id": "SUP-002",
                                   "supplier_name": "Second Source"}],
        category="general_commodities",
    )
    assert report["scores_derived_from_metrics"] == ["SUP-001", "SUP-002"]
    for ranking in report["rankings"]:
        assert ranking["composite_score"] > 0
        assert ranking["recommendation_tier"] != "Do Not Approve"


# 3 — one composite per response ------------------------------------------

def test_scorecard_matches_the_profile_it_is_returned_with() -> None:
    result = run_combined_supplier_evaluation(dict(SAMPLE_SUPPLIER))
    profile_scores = result["profile"]["scores"]
    scorecard = result["scorecard"]

    assert scorecard["composite_score"] == pytest.approx(profile_scores["composite"], abs=0.01)
    for dimension, detail in scorecard["dimension_scores"].items():
        assert detail["raw_score"] == pytest.approx(profile_scores[dimension], abs=0.01)


def test_supplied_scores_cannot_override_the_profile() -> None:
    inflated = dict(SAMPLE_SUPPLIER)
    inflated["scores"] = {"delivery": 100, "quality": 100, "capacity": 100,
                          "financial": 100, "compliance": 100}
    result = run_combined_supplier_evaluation(inflated)
    assert result["scorecard"]["composite_score"] == pytest.approx(
        result["profile"]["scores"]["composite"], abs=0.01
    )


# 4 — JSON wrapper documents ----------------------------------------------

def test_json_wrapper_document_unwraps_every_record() -> None:
    payload = {"quotes": QUOTES * 3}
    body = json.dumps(payload).encode()
    parsed, _ = documents.document_to_records("quotes.json", body, "quotes")
    assert len(parsed.records) == 3
    assert parsed.records[0]["quote_id"] == "Q-QA-1"


def test_json_bare_list_still_works() -> None:
    body = json.dumps(QUOTES * 2).encode()
    parsed, _ = documents.document_to_records("quotes.json", body, "quotes")
    assert len(parsed.records) == 2


# 5 — malformed CSV --------------------------------------------------------

def test_ragged_csv_is_rejected() -> None:
    body = b"quote_id,rfq_id,unit_price\nQ-1,RFQ-1,18.10\nQ-2,RFQ-1\n"
    with pytest.raises(documents.DocumentError) as excinfo:
        documents.document_to_records("quotes.csv", body, "quotes")
    assert "fields" in str(excinfo.value).lower()


def test_unterminated_quote_in_csv_is_rejected() -> None:
    body = b'quote_id,rfq_id,unit_price\nQ-1,RFQ-1,"18.10\nQ-2,RFQ-1,19.35\n'
    with pytest.raises(documents.DocumentError):
        documents.document_to_records("quotes.csv", body, "quotes")


def test_well_formed_csv_with_quoted_commas_still_parses() -> None:
    body = (
        b'quote_id,rfq_id,supplier_name,unit_price\n'
        b'Q-1,RFQ-1,"Meridian Alloy Works, Pune",18.10\n'
    )
    parsed, _ = documents.document_to_records("quotes.csv", body, "quotes")
    assert parsed.records[0]["supplier_name"] == "Meridian Alloy Works, Pune"
