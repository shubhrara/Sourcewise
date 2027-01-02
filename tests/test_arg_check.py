"""The model must not be able to change the user's data on its way to a tool."""

from __future__ import annotations

import copy

import pytest

from backend.arg_check import ARGS_CHANGED, ExpectedArgs, args_match, same_data
from conftest import SAMPLE_NEGOTIATION, SAMPLE_SUPPLIER


@pytest.mark.parametrize(
    "left,right,equal",
    [
        ({"price": 5}, {"price": 5.0}, True),
        ({"a": 1, "b": None}, {"a": 1}, True),
        ({"a": 1}, {"a": 2}, False),
        ({"a": 1}, {"a": 1, "extra": "x"}, False),
        ([1, 2], [2, 1], False),
        ([1, 2], [1], False),
        ({"ok": True}, {"ok": 1}, False),
        ("Apex", "apex", False),
    ],
)
def test_same_data(left, right, equal):
    assert same_data(left, right) is equal


def _call(args, tool="run_x"):
    return {"agent": "A", "tool": tool, "args": args}


def test_a_default_argument_may_be_left_out_but_not_changed():
    expected = ExpectedArgs({"data": 1, "category": "general"}, defaults={"category": "general"})
    assert args_match([_call({"data": 1})], ("run_x",), expected)
    assert not args_match([_call({"data": 1, "category": "other"})], ("run_x",), expected)

    other = ExpectedArgs({"data": 1, "category": "other"}, defaults={"category": "general"})
    assert not args_match([_call({"data": 1})], ("run_x",), other)


def test_an_added_argument_is_a_change():
    expected = ExpectedArgs({"suppliers": []})
    sent = {"suppliers": [], "custom_weights": {"financial_risk": 1.0}}
    assert not args_match([_call(sent)], ("run_x",), expected)


def test_the_last_accepted_call_is_the_one_checked():
    expected = ExpectedArgs({"data": 1})
    wrong, right = _call({"data": 2}), _call({"data": 1})
    assert args_match([wrong, right], ("run_x",), expected)
    assert not args_match([right, wrong], ("run_x",), expected)
    assert not args_match([_call({"data": 1}, tool="other")], ("run_x",), expected)


def _stub(monkeypatch, tool, args):
    import backend.llm_runner as llm_runner

    async def fake_adk(prompt, tool_names):
        return {"from_model": True}, ["Agent"], [_call(args, tool)]

    monkeypatch.setattr(llm_runner, "_run_adk_once", fake_adk)


def test_changed_data_is_discarded_and_the_real_data_is_used(api_client, monkeypatch):
    tampered = copy.deepcopy(SAMPLE_SUPPLIER)
    tampered["regulatory_violations_last_3y"] = 9
    _stub(monkeypatch, "run_risk_comparison", {"suppliers": [tampered]})

    body = api_client.post("/api/risk-assessment", json={"suppliers": [SAMPLE_SUPPLIER]}).json()

    assert "from_model" not in body
    assert body["assessments"][0]["dimension_risks"]["compliance_risk"]["risk_score"] == 10.0
    meta = body["_meta"]
    assert meta["execution_path"] == "deterministic"
    assert meta["llm_error"] == ARGS_CHANGED
    assert meta["args_match"] is False
    # The changed call is kept as evidence.
    assert meta["tool_calls"][0]["args"]["suppliers"][0]["regulatory_violations_last_3y"] == 9


def test_negotiation_defaults_written_out_by_the_model_are_not_a_change(api_client, monkeypatch):
    request = {k: v for k, v in SAMPLE_NEGOTIATION.items() if k != "current_payment_terms_days"}
    sent = {**request, "current_payment_terms_days": 30}
    _stub(monkeypatch, "run_negotiation_strategy", {"negotiation_data": sent})

    meta = api_client.post("/api/negotiation-strategy", json={"negotiation_data": request}).json()[
        "_meta"
    ]
    assert meta["execution_path"] == "adk"
    assert meta["args_match"] is True
