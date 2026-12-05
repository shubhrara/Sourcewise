"""Tests for the deterministic MCP catalogue fallback.

Covers three layers:
  1. question -> tool/argument mapping (pure, no session),
  2. a real call to ``mcp_server.server`` over stdio (proves the fallback uses
     the actual MCP tool and not the database helper directly),
  3. the API contract: the response names ``adk`` or ``deterministic_mcp`` and
     a total failure is a 503 with no fabricated payload.
"""

from __future__ import annotations

import asyncio

import pytest

import backend.main as main
from backend.mcp_catalogue import (
    CATALOGUE_TOOLS,
    CatalogueLookupError,
    DeterministicLookup,
    lookup_from_catalogue,
    plan_lookup,
)


@pytest.mark.parametrize(
    "question,tool,arguments",
    [
        ("Who is supplier 1?", "get_supplier", {"supplier_id": 1}),
        ("Look up SUP-001", "get_supplier", {"supplier_id": 1}),
        ("Show products for supplier 3", "get_supplier_products", {"supplier_id": 3}),
        (
            "Which certifications does SUP-002 hold?",
            "get_supplier_certifications",
            {"supplier_id": 2},
        ),
        ("Who is in Mumbai?", "search_suppliers", {"city": "Mumbai"}),
        ("Any suppliers in Atlantis?", "search_suppliers", {"city": "Atlantis"}),
        ("Find the supplier named Apex", "search_suppliers", {"name_query": "Apex"}),
    ],
)
def test_question_maps_to_a_real_catalogue_tool(question, tool, arguments):
    assert tool in CATALOGUE_TOOLS
    assert plan_lookup(question) == (tool, arguments)


def test_unmappable_question_raises_instead_of_guessing():
    with pytest.raises(CatalogueLookupError) as excinfo:
        plan_lookup("Tell me something interesting about procurement strategy")

    assert "supplier id" in str(excinfo.value)
    assert "city" in str(excinfo.value)


def test_real_mcp_session_executes_get_supplier():
    """The fallback must call the MCP server, not mcp_server.db_service."""
    result = asyncio.run(lookup_from_catalogue("Who is supplier 1?"))

    assert result.tool == "get_supplier"
    assert result.arguments == {"supplier_id": 1}
    assert isinstance(result.result, dict)
    assert result.result.get("company_name")
    assert "get_supplier" in result.session_tools
    assert set(CATALOGUE_TOOLS) <= set(result.session_tools)
    assert result.elapsed_ms >= 0


def test_real_mcp_session_reports_a_missing_city_as_no_matches():
    result = asyncio.run(lookup_from_catalogue("Any suppliers in Atlantis?"))

    assert result.tool == "search_suppliers"
    assert isinstance(result.result, dict)
    assert result.result["match_count"] == 0
    assert result.result["no_matches"] is True
    assert result.result["matches"] == []


def test_api_labels_the_deterministic_mcp_path(api_client, monkeypatch):
    async def fake_lookup(question, timeout=20.0):
        return DeterministicLookup(
            tool="search_suppliers",
            arguments={"city": "Mumbai"},
            result={
                "matches": [{"supplier_id": 1, "company_name": "Apex Merchandising"}],
                "match_count": 1,
                "no_matches": False,
                "message": "1 catalogue suppliers matched.",
            },
            elapsed_ms=12,
            session_tools=list(CATALOGUE_TOOLS),
        )

    monkeypatch.setattr(main, "lookup_from_catalogue", fake_lookup)

    response = api_client.post(
        "/api/catalogue-lookup", json={"question": "Who is in Mumbai?"}
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["catalogue_execution"] == "deterministic_mcp"
    assert body["mcp_calls"] == [
        {
            "agent": "deterministic_mcp",
            "tool": "search_suppliers",
            "args": {"city": "Mumbai"},
        }
    ]
    assert body["match_count"] == 1
    assert body["catalogue_data"]["matches"][0]["supplier_id"] == 1
    assert "deterministic MCP fallback" in body["notice"]
    assert body["_meta"]["execution_path"] == "deterministic"
    assert body["_meta"]["mcp_fallback"]["elapsed_ms"] == 12
    assert "without invoking" in body["_meta"]["adk_error"]


def test_api_labels_the_adk_path(api_client, monkeypatch):
    import backend.llm_runner as llm_runner

    async def fake_adk(prompt, tool_names):
        return (
            {
                "matches": [{"supplier_id": 1, "company_name": "Apex Merchandising"}],
                "match_count": 1,
                "no_matches": False,
                "message": "1 catalogue suppliers matched.",
            },
            ["SourceWise_Orchestrator", "Supplier_Agent"],
            [
                {"agent": "Supplier_Agent", "tool": "get_supplier", "args": {"supplier_id": 1}}
            ],
        )

    monkeypatch.setattr(llm_runner, "_run_adk_once", fake_adk)

    body = api_client.post(
        "/api/catalogue-lookup", json={"question": "Who is supplier 1?"}
    ).json()

    assert body["catalogue_execution"] == "adk"
    assert body["mcp_calls"][0]["tool"] == "get_supplier"
    assert "notice" not in body


def test_api_does_not_return_a_payload_when_both_paths_fail(api_client, monkeypatch):
    async def unavailable(question, timeout=20.0):
        raise CatalogueLookupError("The MCP catalogue session did not answer within 20s.")

    monkeypatch.setattr(main, "lookup_from_catalogue", unavailable)

    response = api_client.post(
        "/api/catalogue-lookup", json={"question": "Who is supplier 1?"}
    )

    assert response.status_code == 503
    detail = response.json()["detail"]
    assert detail["code"] == "catalogue_lookup_failed"
    assert "20s" in detail["deterministic_error"]
    assert "catalogue_data" not in response.json()
