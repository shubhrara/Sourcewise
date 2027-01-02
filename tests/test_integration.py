"""Integration tests for the full API surface.

``test_api.py`` covers contracts on the deterministic path. This module covers
the things that only show up when you exercise the whole stack:

- every structured endpoint returns its *tool* payload verbatim on the ADK path
  and records that provenance,
- every endpoint degrades to a labelled deterministic payload when the model
  fails, in both disabled and quota-exhausted modes,
- malformed input is rejected before it reaches an engine,
- the optional API key actually gates the API,
- an empty data directory bootstraps into a usable database,
- a catalogue lookup that never reaches MCP fails loudly instead of quietly.
"""

from __future__ import annotations

import pytest

from conftest import SAMPLE_NEGOTIATION, SAMPLE_QUOTES, SAMPLE_RFQ, SAMPLE_SUPPLIER

STRUCTURED_ENDPOINTS = [
    ("supplier-evaluation", "/api/supplier-evaluation", {"supplier_data": SAMPLE_SUPPLIER}),
    ("supplier-comparison", "/api/supplier-comparison", {"suppliers": [SAMPLE_SUPPLIER]}),
    ("rfq-analysis", "/api/rfq-analysis", {"rfq_data": SAMPLE_RFQ, "quotes": SAMPLE_QUOTES}),
    ("risk-assessment", "/api/risk-assessment", {"suppliers": [SAMPLE_SUPPLIER]}),
    (
        "negotiation-strategy",
        "/api/negotiation-strategy",
        {"negotiation_data": SAMPLE_NEGOTIATION},
    ),
    (
        "procurement-recommendation",
        "/api/procurement-recommendation",
        {
            "metadata": {"report_id": "RP-1", "title": "T", "category": "Electronics"},
            "suppliers": [
                {
                    "supplier_id": "SUP-001",
                    "supplier_name": "TechSemi Solutions",
                    "country": "United States",
                    "scorecard_score": 92.0,
                }
            ],
        },
    ),
]

ENDPOINT_IDS = [row[0] for row in STRUCTURED_ENDPOINTS]

# The tool each workflow must call. Its arguments are the request body itself.
WORKFLOW_TOOLS = {
    "supplier-evaluation": "run_combined_supplier_evaluation",
    "supplier-comparison": "run_supplier_comparison",
    "rfq-analysis": "run_rfq_comparison",
    "risk-assessment": "run_risk_comparison",
    "negotiation-strategy": "run_negotiation_strategy",
    "procurement-recommendation": "run_procurement_report",
}


def _stub_adk(monkeypatch, *, result, tool="run_something", calls=None):
    """Replace the ADK pass with a canned ``(result, agent_path, tool_calls)``."""
    import backend.llm_runner as llm_runner

    trace = calls if calls is not None else [
        {"agent": "SourceWise_Orchestrator", "tool": "transfer_to_agent", "args": {}},
        {"agent": "Some_Agent", "tool": tool, "args": {}},
    ]

    async def fake_adk(prompt, tool_names):
        return result, ["SourceWise_Orchestrator", "Some_Agent"], trace

    monkeypatch.setattr(llm_runner, "_run_adk_once", fake_adk)


# ---------------------------------------------------------------------------
# ADK-enabled mode
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("workflow,path,payload", STRUCTURED_ENDPOINTS, ids=ENDPOINT_IDS)
def test_adk_tool_payload_is_returned_verbatim_and_recorded(
    api_client, monkeypatch, workflow, path, payload
):
    marker = {"__served_by__": "adk-tool", "workflow": workflow}
    _stub_adk(
        monkeypatch,
        result=marker,
        calls=[{"agent": "Some_Agent", "tool": WORKFLOW_TOOLS[workflow], "args": payload}],
    )

    response = api_client.post(path, json=payload)

    assert response.status_code == 200, response.text
    body = response.json()

    # The tool payload is passed through untouched, with provenance attached.
    assert body["__served_by__"] == "adk-tool"
    assert body["workflow"] == workflow
    meta = body["_meta"]
    assert meta["execution_path"] == "adk"
    assert meta["agent_path"] == ["SourceWise_Orchestrator", "Some_Agent"]
    assert meta["run_id"]

    # The provenance is durable, not just returned.
    runs = api_client.get("/api/history?limit=5").json()["runs"]
    assert runs[0]["run_id"] == meta["run_id"]
    assert runs[0]["workflow"] == workflow
    assert runs[0]["execution_path"] == "adk"

    stored = api_client.get(f"/api/history/{meta['run_id']}").json()
    assert stored["result"]["__served_by__"] == "adk-tool"
    # The persisted request is the normalized model, so every key the caller
    # supplied must appear in it unchanged.
    for key, value in payload.items():
        assert stored["request"][key] == value


@pytest.mark.parametrize("workflow,path,payload", STRUCTURED_ENDPOINTS, ids=ENDPOINT_IDS)
def test_every_endpoint_reports_tool_calls_as_evidence(
    api_client, monkeypatch, workflow, path, payload
):
    _stub_adk(
        monkeypatch,
        result={"ok": True},
        tool="run_risk_comparison",
        calls=[
            {"agent": "SourceWise_Orchestrator", "tool": "transfer_to_agent",
             "args": {"agent_name": "Risk_Agent"}},
            {"agent": "Risk_Agent", "tool": "run_risk_comparison",
             "args": {"suppliers": [{"supplier_id": "SUP-001"}]}},
        ],
    )

    meta = api_client.post(path, json=payload).json()["_meta"]

    tools = [call["tool"] for call in meta["tool_calls"]]
    assert tools == ["transfer_to_agent", "run_risk_comparison"]
    assert meta["tool_calls"][1]["args"]["suppliers"][0]["supplier_id"] == "SUP-001"


# ---------------------------------------------------------------------------
# Deterministic / degraded modes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("workflow,path,payload", STRUCTURED_ENDPOINTS, ids=ENDPOINT_IDS)
def test_llm_disabled_still_serves_every_workflow(
    api_client, monkeypatch, workflow, path, payload
):
    from backend.config import settings

    monkeypatch.setattr(settings, "llm_enabled", False)

    response = api_client.post(path, json=payload)

    assert response.status_code == 200, response.text
    body = response.json()
    meta = body["_meta"]
    assert meta["execution_path"] == "deterministic"
    assert meta["llm_attempts"] == 0
    assert "disabled" in meta["llm_error"].lower()
    # A real payload, produced by the same engine the agent would have called.
    assert isinstance(body, dict) and len(body) > 1


@pytest.mark.parametrize("workflow,path,payload", STRUCTURED_ENDPOINTS, ids=ENDPOINT_IDS)
def test_quota_exhaustion_degrades_with_an_honest_label(
    api_client, monkeypatch, workflow, path, payload
):
    import backend.llm_runner as llm_runner

    async def quota_failure(prompt, tool_names):
        raise RuntimeError(
            "429 RESOURCE_EXHAUSTED: GenerateRequestsPerMinutePerProjectPerModel-FreeTier"
        )

    monkeypatch.setattr(llm_runner, "_run_adk_once", quota_failure)

    response = api_client.post(path, json=payload)

    assert response.status_code == 200, response.text
    meta = response.json()["_meta"]
    assert meta["execution_path"] == "deterministic_error"
    assert "rate limit" in meta["llm_error"].lower()
    # Provider internals never reach the client.
    assert "RESOURCE_EXHAUSTED" not in meta["llm_error"]
    assert meta["llm_attempts"] == 1


def test_wrong_tool_selection_is_visible_in_the_error(api_client, monkeypatch):
    """A specialist calling the *wrong* tool must not look like calling none."""
    import backend.llm_runner as llm_runner

    async def wrong_tool(prompt, tool_names):
        return (
            None,
            ["SourceWise_Orchestrator", "Risk_Agent"],
            [
                {"agent": "SourceWise_Orchestrator", "tool": "transfer_to_agent", "args": {}},
                {"agent": "Risk_Agent", "tool": "run_risk_assessment", "args": {}},
            ],
        )

    monkeypatch.setattr(llm_runner, "_run_adk_once", wrong_tool)

    meta = api_client.post(
        "/api/risk-assessment", json={"suppliers": [SAMPLE_SUPPLIER]}
    ).json()["_meta"]

    assert meta["execution_path"] == "deterministic"
    assert "run_risk_comparison" in meta["llm_error"]
    assert "Tools it did call: run_risk_assessment" in meta["llm_error"]


# ---------------------------------------------------------------------------
# Malformed input
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path,payload",
    [
        ("/api/supplier-evaluation", {}),
        ("/api/supplier-evaluation", {"supplier_data": "not-an-object"}),
        ("/api/supplier-comparison", {"suppliers": []}),
        ("/api/supplier-comparison", {"suppliers": "nope"}),
        ("/api/rfq-analysis", {"rfq_data": {}}),
        ("/api/rfq-analysis", {"quotes": SAMPLE_QUOTES}),
        ("/api/risk-assessment", {"suppliers": []}),
        ("/api/negotiation-strategy", {}),
        ("/api/procurement-recommendation", {"metadata": {}}),
        ("/api/procurement-recommendation", {"metadata": {}, "suppliers": []}),
        ("/api/chat", {"prompt": "   "}),
        ("/api/catalogue-lookup", {"question": ""}),
    ],
)
def test_malformed_requests_are_rejected_before_execution(api_client, path, payload):
    assert api_client.post(path, json=payload).status_code == 422


def test_unknown_route_is_a_404_not_a_crash(api_client):
    assert api_client.post("/api/nope", json={}).status_code == 404


# ---------------------------------------------------------------------------
# Optional authentication
# ---------------------------------------------------------------------------


def test_api_key_gates_the_api_when_configured(api_client, monkeypatch):
    from backend.config import settings

    monkeypatch.setattr(settings, "api_key", "test-secret")

    # Health stays open so a liveness probe needs no secret.
    assert api_client.get("/api/health").status_code == 200

    assert api_client.get("/api/history").status_code == 401
    assert api_client.get("/api/history", headers={"X-API-Key": "wrong"}).status_code == 401

    assert (
        api_client.get("/api/history", headers={"X-API-Key": "test-secret"}).status_code
        == 200
    )
    allowed = api_client.post(
        "/api/supplier-evaluation",
        json={"supplier_data": SAMPLE_SUPPLIER},
        headers={"X-API-Key": "test-secret"},
    )
    assert allowed.status_code == 200


def test_api_is_open_when_no_key_is_configured(api_client):
    from backend.config import settings

    assert settings.api_key == ""
    assert api_client.get("/api/history").status_code == 200


# ---------------------------------------------------------------------------
# Catalogue lookup (MCP through an agent)
# ---------------------------------------------------------------------------


def test_catalogue_lookup_returns_mcp_calls_and_payload(api_client, monkeypatch):
    _stub_adk(
        monkeypatch,
        result={"company_name": "Apex Merchandising", "city": "Mumbai"},
        tool="get_supplier",
        calls=[
            {"agent": "SourceWise_Orchestrator", "tool": "transfer_to_agent", "args": {}},
            {"agent": "Supplier_Agent", "tool": "get_supplier", "args": {"supplier_id": 1}},
        ],
    )

    response = api_client.post(
        "/api/catalogue-lookup", json={"question": "Who is supplier 1?"}
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["catalogue_data"]["company_name"] == "Apex Merchandising"
    assert body["mcp_calls"] == [
        {"agent": "Supplier_Agent", "tool": "get_supplier", "args": {"supplier_id": 1}}
    ]
    assert body["_meta"]["execution_path"] == "adk"


def test_catalogue_lookup_reports_an_explicit_no_match(api_client, monkeypatch):
    """An empty catalogue search must be signalled, not left as a bare []."""
    _stub_adk(
        monkeypatch,
        result={
            "matches": [],
            "match_count": 0,
            "no_matches": True,
            "message": "No catalogue suppliers matched those filters.",
        },
        tool="search_suppliers",
        calls=[
            {
                "agent": "Supplier_Agent",
                "tool": "search_suppliers",
                "args": {"city": "Atlantis"},
            }
        ],
    )

    response = api_client.post(
        "/api/catalogue-lookup", json={"question": "Any suppliers in Atlantis?"}
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["match_count"] == 0
    assert body["no_matches"] is True
    assert "notice" in body
    # The tool's own payload is still returned untouched.
    assert body["catalogue_data"]["matches"] == []


def test_catalogue_lookup_counts_matched_suppliers(api_client, monkeypatch):
    _stub_adk(
        monkeypatch,
        result={
            "matches": [
                {"supplier_id": 1, "company_name": "Apex Merchandising"},
                {"supplier_id": 2, "company_name": "Stellar Precision"},
            ],
            "match_count": 2,
            "no_matches": False,
            "message": "2 catalogue suppliers matched.",
        },
        tool="search_suppliers",
        calls=[
            {"agent": "Supplier_Agent", "tool": "search_suppliers", "args": {"city": "Mumbai"}}
        ],
    )

    body = api_client.post(
        "/api/catalogue-lookup", json={"question": "Who is in Mumbai?"}
    ).json()

    assert body["match_count"] == 2
    assert body["no_matches"] is False
    assert "notice" not in body


def test_history_returns_persisted_tool_calls(api_client, monkeypatch):
    """D-05: history list and detail must expose the stored tool provenance."""
    complete_supplier = {
        "supplier_id": "SUP-001",
        "supplier_name": "TechSemi Solutions",
        "financial_risk": 2.0,
        "operational_risk": 3.0,
        "geographic_risk": 1.5,
        "political_risk": 1.2,
        "supply_chain_risk": 2.5,
        "esg_risk": 1.0,
        "compliance_risk": 2.0,
        "cybersecurity_risk": 3.0,
        "business_continuity_risk": 2.0,
        "natural_disaster_risk": 2.0,
    }
    _stub_adk(
        monkeypatch,
        result={"assessments": []},
        tool="run_risk_comparison",
        calls=[
            {"agent": "SourceWise_Orchestrator", "tool": "transfer_to_agent", "args": {"agent_name": "Risk_Agent"}},
            {"agent": "Risk_Agent", "tool": "run_risk_comparison", "args": {"suppliers": [complete_supplier]}},
        ],
    )

    response = api_client.post(
        "/api/risk-assessment", json={"suppliers": [complete_supplier]}
    )
    assert response.status_code == 200, response.text
    run_id = response.json()["_meta"]["run_id"]

    detail = api_client.get(f"/api/history/{run_id}").json()
    assert [call["tool"] for call in detail["tool_calls"]] == [
        "transfer_to_agent",
        "run_risk_comparison",
    ]
    assert detail["tool_calls"][1]["args"]["suppliers"][0]["supplier_id"] == "SUP-001"

    listed = next(
        run
        for run in api_client.get("/api/history?limit=5").json()["runs"]
        if run["run_id"] == run_id
    )
    assert [call["tool"] for call in listed["tool_calls"]] == [
        "transfer_to_agent",
        "run_risk_comparison",
    ]


def test_catalogue_lookup_fails_loudly_when_both_paths_fail(api_client, monkeypatch):
    """No ADK tool call and no reachable MCP fallback is a 503, not an answer."""
    import backend.main as main
    from backend.mcp_catalogue import CatalogueLookupError

    async def unavailable(question, timeout=20.0):
        raise CatalogueLookupError("The MCP catalogue session failed: no session")

    monkeypatch.setattr(main, "lookup_from_catalogue", unavailable)

    response = api_client.post(
        "/api/catalogue-lookup", json={"question": "Who is supplier 1?"}
    )

    assert response.status_code == 503
    detail = response.json()["detail"]
    assert detail["code"] == "catalogue_lookup_failed"
    assert "No catalogue values were returned" in detail["message"]
    assert "without invoking" in detail["adk_error"]
    assert "no session" in detail["deterministic_error"]
    assert "catalogue_data" not in response.json()

    # The failed attempt is still recorded, so the gap is auditable.
    runs = api_client.get("/api/history?limit=5").json()["runs"]
    assert runs[0]["workflow"] == "catalogue-lookup"
    assert runs[0]["status"] == "failed"


# ---------------------------------------------------------------------------
# Clean-install bootstrap
# ---------------------------------------------------------------------------


def test_empty_data_directory_bootstraps_into_a_usable_database(isolated_db):
    """A fresh checkout has no database; the bootstrap must produce a working one."""
    assert not isolated_db.exists()

    from backend import init_db, repository

    init_db.create_tables()
    init_db.populate_sample_data()

    assert isolated_db.exists()

    from backend.database import get_db_connection

    with get_db_connection() as conn:
        suppliers = conn.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0]
        products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        certifications = conn.execute("SELECT COUNT(*) FROM certifications").fetchone()[0]
        trusted = conn.execute(
            "SELECT COUNT(*) FROM certifications WHERE trust_score IS NOT NULL"
        ).fetchone()[0]

    assert suppliers == 60
    assert products > 0
    assert certifications == suppliers
    assert trusted == suppliers, "trust_score was not backfilled on a clean install"

    # Re-running must be idempotent, not additive.
    init_db.populate_sample_data()
    with get_db_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0] == 60

    # And the run-history schema must come up on the same fresh database.
    repository.ensure_schema()
    run_id = repository.save_run(
        workflow="bootstrap", meta={"execution_path": "deterministic"}, request_payload={},
        result={},
    )
    assert repository.get_run(run_id)["workflow"] == "bootstrap"


def test_persistence_survives_a_new_connection(isolated_db):
    """Runs are durable across connections, not cached in memory."""
    from backend import repository

    run_id = repository.save_run(
        workflow="durability-check",
        meta={"execution_path": "adk", "agent_path": ["SourceWise_Orchestrator"]},
        request_payload={"supplier_id": "SUP-001"},
        result={"profile": {"supplier_name": "TechSemi Solutions"}},
    )

    # A separate connection, as a restarted process would open.
    fetched = repository.get_run(run_id)
    assert fetched["execution_path"] == "adk"
    assert fetched["result"]["profile"]["supplier_name"] == "TechSemi Solutions"
    assert fetched["agent_path"] == ["SourceWise_Orchestrator"]
