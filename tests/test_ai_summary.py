"""The AI summary may explain the numbers, but never add one."""

from __future__ import annotations

import asyncio

import pytest

from agents.risk_agent import run_risk_comparison
from backend import ai_summary
from conftest import SAMPLE_SUPPLIER

RISK_RESULT = run_risk_comparison([SAMPLE_SUPPLIER])
RISK_SCORE = RISK_RESULT["assessments"][0]["overall_risk_score"]


def _model_says(monkeypatch, text):
    async def fake(prompt):
        return text

    monkeypatch.setattr(ai_summary, "_generate_text", fake)


@pytest.mark.parametrize(
    "text,extra",
    [
        ("The price is 1,500.50 dollars.", []),
        ("The price is 1500.5 dollars, for 3 suppliers.", []),
        ("The price is 1,600 dollars.", ["1600"]),
        ("Ask for a 12% discount.", ["12"]),
        ("No numbers here.", []),
    ],
)
def test_unsupported_numbers(text, extra):
    assert ai_summary.unsupported_numbers(text, {"price": 1500.5, "count": 3}) == extra


def _risk_call(monkeypatch):
    import backend.llm_runner as llm_runner

    async def fake_adk(prompt, tool_names):
        call = {
            "agent": "Risk_Agent",
            "tool": "run_risk_comparison",
            "args": {"suppliers": [SAMPLE_SUPPLIER]},
        }
        return RISK_RESULT, ["Risk_Agent"], [call]

    monkeypatch.setattr(llm_runner, "_run_adk_once", fake_adk)


def _post(api_client):
    return api_client.post("/api/risk-assessment", json={"suppliers": [SAMPLE_SUPPLIER]}).json()


def test_a_faithful_summary_is_returned_and_saved(api_client, monkeypatch):
    _risk_call(monkeypatch)
    text = f"TechSemi Solutions scores {RISK_SCORE} overall."
    _model_says(monkeypatch, text)

    body = _post(api_client)

    assert body["ai_summary"] == text
    assert body["_meta"]["ai_summary_status"] == "ok"
    saved = api_client.get(f"/api/history/{body['_meta']['run_id']}").json()
    assert saved["result"]["ai_summary"] == text


def test_an_invented_number_removes_the_summary_but_keeps_the_result(api_client, monkeypatch):
    _risk_call(monkeypatch)
    _model_says(monkeypatch, "The supplier scores 99.9 overall.")

    body = _post(api_client)

    assert body["ai_summary"] is None
    assert body["_meta"]["ai_summary_status"] == "numbers_mismatch"
    assert body["_meta"]["execution_path"] == "adk"
    assert body["assessments"][0]["overall_risk_score"] == RISK_SCORE


def test_a_model_failure_or_timeout_gives_no_summary(monkeypatch):
    async def slow(prompt):
        await asyncio.sleep(5)

    monkeypatch.setattr(ai_summary, "_generate_text", slow)
    monkeypatch.setattr(ai_summary.settings, "ai_summary_timeout_seconds", 0.01)
    assert asyncio.run(ai_summary.write_summary("risk-assessment", RISK_RESULT)) == (None, "error")


def test_the_rule_based_path_never_asks_for_a_summary(api_client):
    body = _post(api_client)
    assert body["ai_summary"] is None
    assert body["_meta"]["ai_summary_status"] == "not_run"


def test_other_workflows_have_no_summary_field(api_client):
    body = api_client.post("/api/supplier-evaluation", json={"supplier_data": SAMPLE_SUPPLIER}).json()
    assert "ai_summary" not in body


def test_the_summary_is_written_through_a_real_adk_run(monkeypatch):
    """Run the real agent code with a fake model, so the wiring itself is tested."""
    from google.adk.models import BaseLlm, LlmResponse
    from google.genai import types

    import backend.llm_models as llm_models

    seen = {}

    class FakeLlm(BaseLlm):
        async def generate_content_async(self, llm_request, stream=False):
            seen["text"] = llm_request.contents[-1].parts[0].text
            yield LlmResponse(
                content=types.Content(role="model", parts=[types.Part(text="All good.")])
            )

    monkeypatch.setattr(llm_models, "build_agent_model", lambda: FakeLlm(model="fake"))
    result = asyncio.run(ai_summary.write_summary("risk-assessment", RISK_RESULT))
    assert result == ("All good.", "ok")
    assert "<data>" in seen["text"] and "TechSemi Solutions" in seen["text"]
