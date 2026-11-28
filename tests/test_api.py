"""API contract tests.

The ADK path is stubbed by the ``api_client`` fixture, so these tests assert
that the HTTP surface, validation, provenance metadata and fallback behaviour
are correct without spending model quota.
"""

from __future__ import annotations

from conftest import SAMPLE_NEGOTIATION, SAMPLE_QUOTES, SAMPLE_RFQ, SAMPLE_SUPPLIER

STRUCTURED_ENDPOINTS = [
    ("/api/supplier-evaluation", {"supplier_data": SAMPLE_SUPPLIER}),
    ("/api/supplier-comparison", {"suppliers": [SAMPLE_SUPPLIER]}),
    ("/api/rfq-analysis", {"rfq_data": SAMPLE_RFQ, "quotes": SAMPLE_QUOTES}),
    ("/api/risk-assessment", {"suppliers": [SAMPLE_SUPPLIER]}),
    ("/api/negotiation-strategy", {"negotiation_data": SAMPLE_NEGOTIATION}),
    (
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


def test_health_reports_status_and_execution_counters(api_client):
    response = api_client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "total_runs" in body["execution"]
    assert "suppliers" in body["datasets"]


def test_all_structured_endpoints_return_ok_with_provenance(api_client):
    for path, payload in STRUCTURED_ENDPOINTS:
        response = api_client.post(path, json=payload)

        assert response.status_code == 200, f"{path} -> {response.text}"
        body = response.json()
        assert "_meta" in body, f"{path} is missing provenance metadata"
        # The stub never produces a tool result, so the deterministic engine
        # must serve the payload and say so.
        assert body["_meta"]["execution_path"] == "deterministic"
        assert body["_meta"]["run_id"]
        assert body["_meta"]["duration_ms"] >= 0


def test_adk_path_is_reported_when_tool_result_is_captured(api_client, monkeypatch):
    import backend.llm_runner as llm_runner

    async def fake_adk(prompt, tool_names):
        return (
            ({"stub": True, "profile": {}, "scorecard": {}}),
            ["SourceWise_Orchestrator", "Supplier_Agent"],
            [
                {
                    "agent": "SourceWise_Orchestrator",
                    "tool": "transfer_to_agent",
                    "args": {"agent_name": "Supplier_Agent"},
                },
                {
                    "agent": "Supplier_Agent",
                    "tool": "run_combined_supplier_evaluation",
                    "args": {"supplier_data": {"supplier_id": "SUP-001"}},
                },
            ],
        )

    monkeypatch.setattr(llm_runner, "_run_adk_once", fake_adk)

    response = api_client.post(
        "/api/supplier-evaluation", json={"supplier_data": SAMPLE_SUPPLIER}
    )

    assert response.status_code == 200
    meta = response.json()["_meta"]
    assert meta["execution_path"] == "adk"
    assert meta["agent_path"] == ["SourceWise_Orchestrator", "Supplier_Agent"]


def test_supplier_evaluation_payload_matches_frontend_contract(api_client):
    response = api_client.post(
        "/api/supplier-evaluation", json={"supplier_data": SAMPLE_SUPPLIER}
    )
    body = response.json()

    assert set(body["profile"]) >= {
        "supplier_id",
        "supplier_name",
        "scores",
        "labels",
        "reasons",
        "risks",
        "flags",
        "recommendation",
        "recommendation_reason",
        "confidence_level",
        # Descriptive attributes the UI renders (previously absent from the API).
        "country",
        "region",
        "industry",
        "certifications",
        "annual_revenue_usd",
        "credit_rating",
        "current_utilisation_pct",
        "years_in_business",
    }
    assert set(body["scorecard"]) >= {
        "dimension_scores",
        "composite_score",
        "overall_label",
        "recommendation_tier",
        "strengths",
        "weaknesses",
    }


def test_quota_error_degrades_to_deterministic_with_reason(api_client, monkeypatch):
    import backend.llm_runner as llm_runner

    async def quota_failure(prompt, tool_names):
        raise RuntimeError("429 RESOURCE_EXHAUSTED: quota exceeded")

    monkeypatch.setattr(llm_runner, "_run_adk_once", quota_failure)

    response = api_client.post("/api/risk-assessment", json={"suppliers": [SAMPLE_SUPPLIER]})

    assert response.status_code == 200
    meta = response.json()["_meta"]
    assert meta["execution_path"] == "deterministic_error"
    assert "rate limit" in (meta["llm_error"] or "").lower()


def test_chat_returns_503_on_llm_failure(api_client, monkeypatch):
    # backend.main imports run_conversation into its own namespace, so the
    # handler is patched there rather than on the source module.
    async def quota_failure(prompt):
        raise RuntimeError("429 RESOURCE_EXHAUSTED: quota exceeded")

    monkeypatch.setattr("backend.main.run_conversation", quota_failure)

    response = api_client.post("/api/chat", json={"prompt": "hello"})

    assert response.status_code == 503
    detail = response.json()["detail"]
    assert "rate limit" in detail.lower()
    # The raw provider payload must not leak to the client.
    assert "RESOURCE_EXHAUSTED" not in detail


def test_chat_reports_disabled_llm_clearly(api_client, monkeypatch):
    from backend.config import settings

    monkeypatch.setattr(settings, "llm_enabled", False)

    response = api_client.post("/api/chat", json={"prompt": "DDP vs FOB?"})

    assert response.status_code == 503
    assert "disabled" in response.json()["detail"].lower()


def test_structured_workflow_reports_disabled_llm(api_client, monkeypatch):
    from backend.config import settings

    monkeypatch.setattr(settings, "llm_enabled", False)

    response = api_client.post(
        "/api/supplier-evaluation", json={"supplier_data": SAMPLE_SUPPLIER}
    )

    assert response.status_code == 200
    meta = response.json()["_meta"]
    assert meta["execution_path"] == "deterministic"
    assert "disabled" in meta["llm_error"].lower()


def test_chat_success_returns_agent_path(api_client, monkeypatch):
    from backend.llm_runner import ExecutionMeta

    async def fake_conversation(prompt):
        meta = ExecutionMeta(execution_path="adk", agent_path=["SourceWise_Orchestrator"])
        return "DDP and FOB differ in who bears import duty.", meta

    monkeypatch.setattr("backend.main.run_conversation", fake_conversation)

    response = api_client.post("/api/chat", json={"prompt": "DDP vs FOB?"})

    assert response.status_code == 200
    body = response.json()
    assert body["execution_path"] == "adk"
    assert body["agent_path"] == ["SourceWise_Orchestrator"]


def test_validation_rejects_empty_supplier_lists(api_client):
    response = api_client.post("/api/risk-assessment", json={"suppliers": []})
    assert response.status_code == 422

    response = api_client.post("/api/rfq-analysis", json={"rfq_data": {}, "quotes": []})
    assert response.status_code == 422


def test_validation_rejects_empty_chat_prompt(api_client):
    assert api_client.post("/api/chat", json={"prompt": ""}).status_code == 422


def test_demo_datasets_are_listed_and_served(api_client):
    listing = api_client.get("/api/demo-datasets").json()["datasets"]
    names = {item["name"] for item in listing}
    assert {"suppliers", "rfqs", "quotes"} <= names
    assert all(item["available"] for item in listing)

    payload = api_client.get("/api/demo-datasets/suppliers").json()
    assert payload["name"] == "suppliers"
    assert len(payload["data"]) == 20


def test_unknown_dataset_returns_404(api_client):
    assert api_client.get("/api/demo-datasets/secrets").status_code == 404


def test_history_records_completed_runs(api_client):
    api_client.post("/api/supplier-evaluation", json={"supplier_data": SAMPLE_SUPPLIER})

    runs = api_client.get("/api/history?limit=5").json()["runs"]

    assert runs
    assert runs[0]["workflow"] == "supplier-evaluation"
    assert runs[0]["execution_path"] == "deterministic"

    detail = api_client.get(f"/api/history/{runs[0]['run_id']}").json()
    assert detail["request"]["supplier_data"]["supplier_id"] == "SUP-001"
    assert "profile" in detail["result"]


def test_missing_run_returns_404(api_client):
    assert api_client.get("/api/history/run-does-not-exist").status_code == 404


def test_cors_is_scoped_to_known_origins(api_client):
    allowed = api_client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    blocked = api_client.get("/api/health", headers={"Origin": "http://evil.example"})
    assert blocked.headers.get("access-control-allow-origin") is None
