"""Run the offline evaluation in pytest, and test the live evaluation's maths."""

from __future__ import annotations

import pytest

from evals.common import WORKFLOWS, load_cases, mismatches, run_engine
from evals.run_live import choose_cases, classify, compute_metrics, percentile, record_run

CASES = load_cases()


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_engine_gives_the_hand_worked_answer(case):
    assert mismatches(run_engine(case), case["expected"]) == []


def test_there_are_five_unique_cases_per_workflow():
    assert len({case["id"] for case in CASES}) == len(CASES)
    for workflow in WORKFLOWS:
        assert sum(case["workflow"] == workflow for case in CASES) == 5
    assert len(choose_cases(2)) == 12


def test_mismatches_reports_wrong_and_missing_values():
    result = {"a": [{"b": 1.0}]}
    assert mismatches(result, {"a.0.b": 1.0}) == []
    assert mismatches(result, {"a.0.b": 2.0, "a.1.b": 1.0}) == [
        "a.0.b: expected 2.0, got 1.0",
        "a.1.b: missing",
    ]


@pytest.mark.parametrize(
    "status,meta,outcome",
    [
        (200, {"execution_path": "adk"}, "VERIFIED"),
        (200, {"execution_path": "deterministic", "llm_error": "args_changed"}, "FALLBACK"),
        (200, {"execution_path": "deterministic_error", "llm_error": "rate limit was hit"}, "BLOCKED"),
        (429, {}, "BLOCKED"),
        (500, {}, "FAILED"),
    ],
)
def test_classify(status, meta, outcome):
    assert classify(status, meta) == outcome


def test_percentile_uses_a_measured_value():
    assert percentile([], 95) is None
    assert percentile([300, 100, 200], 50) == 200
    assert percentile(list(range(1, 101)), 95) == 95


def test_metrics_leave_out_runs_blocked_by_quota():
    case = next(case for case in CASES if case["workflow"] == "risk-assessment")
    good = {
        **run_engine(case),
        "_meta": {
            "execution_path": "adk",
            "agent_path": ["SourceWise_Orchestrator", "Risk_Agent"],
            "args_match": True,
            "ai_summary_status": "ok",
            "duration_ms": 1000,
        },
    }
    changed = {
        **run_engine(case),
        "_meta": {
            "execution_path": "deterministic",
            "agent_path": ["SourceWise_Orchestrator"],
            "llm_error": "args_changed",
            "args_match": False,
            "ai_summary_status": "not_run",
            "duration_ms": 3000,
        },
    }
    runs = [record_run(case, 200, good), record_run(case, 200, changed), record_run(case, 429, {})]

    metrics = compute_metrics(runs)

    assert metrics["runs"] == 2
    assert metrics["blocked_by_quota"] == 1
    assert metrics["routing_accuracy"] == {"rate": 0.5, "count": 1, "of": 2}
    assert metrics["argument_fidelity"] == {"rate": 0.5, "count": 1, "of": 2}
    assert metrics["expected_answer_rate"]["rate"] == 1.0
    assert metrics["summary_faithfulness"] == {"rate": 1.0, "count": 1, "of": 1}
    assert metrics["latency_p95_ms"] == 3000
    assert compute_metrics([])["tool_call_rate"] == {"rate": None, "count": 0, "of": 0}
