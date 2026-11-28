"""Document intake tests.

These run against the real generated fixtures in
``artifacts/verification/sample_documents`` — the same PDFs, CSVs and JSON that
the browser verification uploads. Nothing here is a hand-built mock, so a
change to PDF generation or to the parser shows up immediately.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

FIXTURES = (
    Path(__file__).resolve().parent.parent
    / "artifacts"
    / "verification"
    / "sample_documents"
)

pytestmark = pytest.mark.skipif(
    not FIXTURES.exists(),
    reason="fixtures missing; run scripts/generate_test_data.py first",
)


def read(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


# ---------------------------------------------------------------------------
# PDF extraction
# ---------------------------------------------------------------------------


def test_supplier_pdf_yields_a_complete_record():
    from backend.documents import document_to_records

    parsed, extraction = document_to_records("supplier_SUP-001.pdf", read("supplier_SUP-001.pdf"), "supplier")

    assert extraction.parser == "pdf:text-layer"
    assert extraction.pages == 1
    assert len(parsed.records) == 1

    record = parsed.records[0]
    assert record["supplier_id"] == "SUP-001"
    assert record["supplier_name"] == "Apex Semiconductor Solutions"
    assert record["country"] == "Taiwan"
    assert record["on_time_delivery_pct"] == 98.5
    assert record["defect_rate_pct"] == 0.15
    assert record["credit_rating"] == "A"
    assert record["certifications"] == ["ISO 9001", "ISO 14001", "ISO 27001", "IATF 16949"]
    assert record["export_control_compliant"] is True
    assert record["single_source_risk"] is False
    assert parsed.warnings == []


def test_extracted_supplier_pdf_is_accepted_by_the_scoring_engine():
    """The extracted record must be directly usable, not just non-empty."""
    from backend.documents import document_to_records
    from agents.supplier_agent import run_combined_supplier_evaluation

    parsed, _ = document_to_records("supplier_SUP-001.pdf", read("supplier_SUP-001.pdf"), "supplier")
    result = run_combined_supplier_evaluation(supplier_data=parsed.records[0])

    assert result["profile"]["supplier_name"] == "Apex Semiconductor Solutions"
    # Descriptive context survived the round trip through a PDF.
    assert result["profile"]["country"] == "Taiwan"
    assert result["profile"]["certifications"]
    assert result["scorecard"]["composite_score"] > 60


def test_incomplete_supplier_pdf_still_parses_and_reports_gaps():
    from backend.documents import document_to_records

    parsed, _ = document_to_records(
        "supplier_SUP-008_incomplete.pdf", read("supplier_SUP-008_incomplete.pdf"), "supplier"
    )

    record = parsed.records[0]
    assert record["supplier_id"] == "SUP-008"
    assert "esg_score" not in record
    assert "geographic_risk_score" not in record


def test_high_risk_supplier_pdf_preserves_the_risk_signals():
    from backend.documents import document_to_records

    parsed, _ = document_to_records(
        "supplier_SUP-004_high_risk.pdf", read("supplier_SUP-004_high_risk.pdf"), "supplier"
    )
    record = parsed.records[0]

    assert record["on_time_delivery_pct"] == 86.0
    assert record["regulatory_violations_last_3y"] == 2
    assert record["export_control_compliant"] is False
    assert record["single_source_risk"] is True


def test_rfq_pdf_yields_a_usable_rfq():
    from backend.documents import document_to_records

    parsed, _ = document_to_records("rfq_RFQ-1001.pdf", read("rfq_RFQ-1001.pdf"), "rfq")
    record = parsed.records[0]

    assert record["rfq_id"] == "RFQ-1001"
    assert record["required_quantity"] == 25_000
    assert record["target_unit_price"] == 42.5
    assert record["required_incoterms"] == "DDP"
    assert record["required_certifications"] == ["ISO 9001", "IATF 16949"]


def test_quotation_pdf_yields_every_quote_row():
    from backend.documents import document_to_records

    parsed, _ = document_to_records("quotes_RFQ-1001.pdf", read("quotes_RFQ-1001.pdf"), "quotes")

    assert len(parsed.records) == 3
    by_id = {r["quote_id"]: r for r in parsed.records}
    assert by_id["Q-1001-A"]["unit_price"] == 40.0
    assert by_id["Q-1001-A"]["lead_time_days"] == 18
    assert by_id["Q-1001-B"]["unit_price"] == 36.8
    assert by_id["Q-1001-B"]["lead_time_days"] == 34
    assert by_id["Q-1001-C"]["unit_price"] == 47.9


def test_quotation_pdf_is_accepted_by_the_rfq_engine():
    from backend.documents import document_to_records
    from agents.rfq_agent import run_rfq_comparison

    quotes, _ = document_to_records("quotes_RFQ-1001.pdf", read("quotes_RFQ-1001.pdf"), "quotes")
    rfq, _ = document_to_records("rfq_RFQ-1001.pdf", read("rfq_RFQ-1001.pdf"), "rfq")

    result = run_rfq_comparison(rfq_data=rfq.records[0], quotes=quotes.records)

    assert len(result["evaluations"]) == 3
    assert result["rankings"]
    # The expensive quote must not win on commercial terms.
    commercial = result["best_commercial_supplier"]
    assert commercial != "Vanguard Precision Components"


def test_proposal_pdf_yields_header_and_rows():
    from backend.documents import document_to_records

    parsed, _ = document_to_records(
        "proposal_PR-TEST-2026-001.pdf", read("proposal_PR-TEST-2026-001.pdf"), "proposal"
    )

    # Header fields plus one record per 'Supplier:' row.
    assert len(parsed.records) == 3
    first = parsed.records[0]
    assert first["supplier_id"] == "SUP-001"
    assert first["scorecard_score"] == pytest.approx(92.2, abs=0.2)
    assert first["overall_risk_score"] == 24.0

    # The report header stays separate from the per-supplier rows.
    assert parsed.metadata["report_id"] == "PR-TEST-2026-001"
    assert parsed.metadata["category"] == "critical_components"


# ---------------------------------------------------------------------------
# Negative paths
# ---------------------------------------------------------------------------


def test_scanned_pdf_is_rejected_with_an_explanation():
    from backend.documents import DocumentError, document_to_records

    with pytest.raises(DocumentError) as excinfo:
        document_to_records(
            "quote_scanned_no_text.pdf", read("quote_scanned_no_text.pdf"), "quotes"
        )

    message = excinfo.value.message
    assert "no extractable text" in message
    assert "OCR" in message


def test_corrupted_pdf_is_rejected_not_crashed():
    from backend.documents import DocumentError, document_to_records

    with pytest.raises(DocumentError) as excinfo:
        document_to_records("corrupted.pdf", read("corrupted.pdf"), "supplier")

    assert excinfo.value.status_code == 422
    assert "could not be read" in excinfo.value.message


def test_truncated_pdf_is_rejected():
    from backend.documents import DocumentError, document_to_records

    with pytest.raises(DocumentError):
        document_to_records("truncated.pdf", read("truncated.pdf"), "supplier")


def test_empty_upload_is_rejected():
    from backend.documents import DocumentError, extract_text

    with pytest.raises(DocumentError) as excinfo:
        extract_text("empty.pdf", b"")
    assert "empty" in excinfo.value.message.lower()


def test_unknown_kind_is_refused():
    from backend.documents import DocumentError, parse_records

    with pytest.raises(DocumentError) as excinfo:
        parse_records("Supplier Name: X", "invoice")
    assert excinfo.value.status_code == 415


def test_document_without_recognisable_fields_is_rejected():
    from backend.documents import DocumentError, parse_records

    with pytest.raises(DocumentError) as excinfo:
        parse_records("Lorem ipsum dolor sit amet, no labelled fields here.", "supplier")
    assert "No procurement records" in excinfo.value.message


def test_missing_required_field_is_an_error_not_a_silent_default():
    from backend.documents import DocumentError, parse_records

    with pytest.raises(DocumentError) as excinfo:
        # No supplier_id or supplier_name.
        parse_records("Country: Taiwan\nESG Score: 88", "supplier")
    assert "missing required field" in excinfo.value.message


def test_out_of_range_value_is_warned_about():
    from backend.documents import document_to_records

    text = b"Supplier ID: SUP-999\nSupplier Name: Bad Numbers Ltd\nOn Time Delivery Pct: 143\n"
    parsed, _ = document_to_records("bad.txt", text, "supplier")

    assert any("outside the expected range" in w for w in parsed.warnings)


# ---------------------------------------------------------------------------
# CSV and JSON
# ---------------------------------------------------------------------------


def test_supplier_csv_yields_all_twelve_rows():
    from backend.documents import document_to_records

    parsed, extraction = document_to_records("suppliers.csv", read("suppliers.csv"), "suppliers")

    assert extraction.parser == "csv"
    assert len(parsed.records) == 12
    ids = {r["supplier_id"] for r in parsed.records}
    assert {"SUP-001", "SUP-004", "SUP-008", "SUP-012"} <= ids


def test_quote_csv_rows_are_numeric():
    from backend.documents import document_to_records

    parsed, _ = document_to_records("quotes.csv", read("quotes.csv"), "quotes")

    assert len(parsed.records) == 9
    for record in parsed.records:
        assert isinstance(record["unit_price"], float)
        assert isinstance(record["lead_time_days"], int)


def test_json_document_is_passed_through_structured():
    from backend.documents import document_to_records

    parsed, extraction = document_to_records(
        "suppliers_sup-001.json", read("suppliers_sup-001.json"), "supplier"
    )

    assert extraction.parser == "json"
    assert parsed.records[0]["supplier_id"] == "SUP-001"


def test_malformed_json_is_rejected():
    from backend.documents import DocumentError, extract_text

    with pytest.raises(DocumentError) as excinfo:
        extract_text("broken.json", b"{ this is not json ")
    assert "not valid JSON" in excinfo.value.message


# ---------------------------------------------------------------------------
# Fixture hygiene
# ---------------------------------------------------------------------------


def test_every_fixture_record_is_labelled_as_test_data():
    """Generated data must never be mistakable for real procurement records."""
    manifest = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["is_test_data"] is True
    assert manifest["data_source"] == "sourcewise_test_fixture"
    assert manifest["counts"]["suppliers"] >= 10

    for name in ("suppliers_all.json", "quotes_all.json", "rfqs_all.json"):
        records = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
        assert all(r.get("is_test_data") is True for r in records), name


def test_reset_is_refused_without_the_marker(tmp_path, monkeypatch):
    """The seed script must not be able to delete a directory it did not create."""
    import scripts.generate_test_data as generator

    monkeypatch.setattr(generator, "OUT_DIR", tmp_path)
    (tmp_path / "important_user_file.json").write_text("{}", encoding="utf-8")

    assert generator.reset() == 1
    assert (tmp_path / "important_user_file.json").exists()


def test_generation_is_idempotent():
    """Re-running the generator must not change the file set."""
    import scripts.generate_test_data as generator

    before = sorted(p.name for p in FIXTURES.iterdir() if p.is_file())
    assert generator.main() == 0
    after = sorted(p.name for p in FIXTURES.iterdir() if p.is_file())
    assert before == after
