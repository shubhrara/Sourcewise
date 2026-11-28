"""Automated coverage for the SourceWise MCP tools.

This replaces the previous hand-run ``test_mcp_client.py`` script with assertions.
The MCP server is also exercised end-to-end over stdio in
``tests/test_mcp_transport.py``.
"""

from __future__ import annotations

import mcp_server.tools as tools


def test_search_suppliers_filters_by_city():
    result = tools.search_suppliers(city="Mumbai")

    assert result["match_count"] > 0, "expected at least one seeded supplier in Mumbai"
    assert result["no_matches"] is False
    assert all("Mumbai" in row["city"] for row in result["matches"])
    assert str(result["match_count"]) in result["message"]


def test_search_suppliers_respects_min_rating():
    result = tools.search_suppliers(min_rating=4.5)

    assert result["matches"]
    assert all(row["rating"] >= 4.5 for row in result["matches"])


def test_search_suppliers_reports_no_matches_explicitly():
    """A zero-result search must say so, not hand back a bare empty list."""
    result = tools.search_suppliers(city="Atlantis")

    assert result["matches"] == []
    assert result["match_count"] == 0
    assert result["no_matches"] is True
    # The message is what the model reads; it must forbid inventing a supplier.
    assert "no catalogue suppliers matched" in result["message"].lower()
    assert "do not name a supplier" in result["message"].lower()


def test_search_suppliers_for_procurement_uses_the_same_envelope():
    matched = tools.search_suppliers_for_procurement(limit=2)
    empty = tools.search_suppliers_for_procurement(min_trust_score=1_000_000)

    assert matched["no_matches"] is False
    assert matched["match_count"] == len(matched["matches"]) > 0
    assert empty["no_matches"] is True
    assert empty["matches"] == []


def test_get_supplier_returns_row_or_none():
    supplier = tools.get_supplier(1)

    assert supplier is not None
    assert supplier["supplier_id"] == 1
    assert tools.get_supplier(10_000_000) is None


def test_get_supplier_products_and_certifications():
    products = tools.get_supplier_products(1)
    certification = tools.get_supplier_certifications(1)

    assert isinstance(products, list)
    assert certification is not None
    assert certification["supplier_id"] == 1
    assert "trust_score" in certification


def test_supplier_profile_file_is_served():
    profile = tools.get_supplier_profile(1)

    # Previously the directory was empty and this always returned "not found".
    assert "not found" not in profile.lower()
    assert profile.startswith("# ")


def test_rfq_template_is_served():
    template = tools.load_rfq_template("standard_rfq")

    assert "not found" not in template.lower()
    assert "RFQ" in template


def test_rfq_template_rejects_path_traversal():
    result = tools.load_rfq_template("../../etc/passwd")

    assert "not found" in result.lower()


def test_procurement_inputs_tool_reports_missing_supplier():
    result = tools.get_supplier_procurement_inputs(10_000_000)

    assert "error" in result
