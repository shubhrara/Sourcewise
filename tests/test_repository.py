"""Tests for workflow persistence."""

from __future__ import annotations

import sqlite3

from backend import repository


def _meta(**overrides):
    meta = {
        "execution_path": "deterministic",
        "agent_path": ["SourceWise_Orchestrator"],
        "llm_attempts": 1,
        "llm_error": None,
        "duration_ms": 12,
        "tool_calls": [],
    }
    meta.update(overrides)
    return meta


_TOOL_CALLS = [
    {"agent": "SourceWise_Orchestrator", "tool": "transfer_to_agent", "args": {"agent_name": "Risk_Agent"}},
    {
        "agent": "Risk_Agent",
        "tool": "run_risk_comparison",
        "args": {"suppliers": [{"supplier_id": "SUP-001"}]},
    },
]


def test_save_and_list_run(isolated_db):
    repository.ensure_schema()

    run_id = repository.save_run(
        workflow="supplier-evaluation",
        meta=_meta(),
        request_payload={"supplier_data": {"supplier_id": "SUP-001"}},
        result={"profile": {"composite": 88.0}},
    )

    runs = repository.list_runs(limit=10)

    assert any(run["run_id"] == run_id for run in runs)
    stored = next(run for run in runs if run["run_id"] == run_id)
    assert stored["workflow"] == "supplier-evaluation"
    assert stored["execution_path"] == "deterministic"
    assert stored["agent_path"] == ["SourceWise_Orchestrator"]


def test_get_run_returns_full_payloads(isolated_db):
    repository.ensure_schema()
    run_id = repository.save_run(
        workflow="risk-assessment",
        meta=_meta(execution_path="adk", duration_ms=1234),
        request_payload={"suppliers": [{"supplier_id": "SUP-001"}]},
        result={"assessments": [{"overall_risk_score": 42.0}]},
    )

    run = repository.get_run(run_id)

    assert run is not None
    assert run["execution_path"] == "adk"
    assert run["duration_ms"] == 1234
    assert run["request"]["suppliers"][0]["supplier_id"] == "SUP-001"
    assert run["result"]["assessments"][0]["overall_risk_score"] == 42.0


def test_execution_stats_groups_by_path(isolated_db):
    repository.ensure_schema()
    repository.save_run(workflow="w", meta=_meta(execution_path="adk"), request_payload={}, result={})
    repository.save_run(workflow="w", meta=_meta(execution_path="adk"), request_payload={}, result={})
    repository.save_run(
        workflow="w",
        meta=_meta(execution_path="deterministic"),
        request_payload={},
        result={},
    )

    stats = repository.execution_stats()

    assert stats["total_runs"] == 3
    assert stats["by_execution_path"]["adk"] == 2
    assert stats["by_execution_path"]["deterministic"] == 1


def test_missing_run_returns_none(isolated_db):
    repository.ensure_schema()
    assert repository.get_run("nope") is None


def test_tool_calls_are_persisted_and_survive_a_new_connection(isolated_db):
    """Tool provenance must be durable, not just present in the live response."""
    repository.ensure_schema()
    run_id = repository.save_run(
        workflow="risk-assessment",
        meta=_meta(execution_path="adk", agent_path=["SourceWise_Orchestrator", "Risk_Agent"],
                   tool_calls=_TOOL_CALLS),
        request_payload={"suppliers": [{"supplier_id": "SUP-001"}]},
        result={"assessments": []},
    )

    # A separate sqlite3 connection: proves the value is on disk, not in memory.
    with sqlite3.connect(isolated_db) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT tool_calls FROM evaluation_runs WHERE run_id = ?", (run_id,)
        ).fetchone()
    assert row["tool_calls"], "tool_calls column is empty on disk"

    fetched = repository.get_run(run_id)
    assert [c["tool"] for c in fetched["tool_calls"]] == [
        "transfer_to_agent",
        "run_risk_comparison",
    ]
    assert fetched["tool_calls"][1]["args"]["suppliers"][0]["supplier_id"] == "SUP-001"

    listed = next(r for r in repository.list_runs(limit=10) if r["run_id"] == run_id)
    assert [c["tool"] for c in listed["tool_calls"]] == [
        "transfer_to_agent",
        "run_risk_comparison",
    ]


def test_legacy_database_is_migrated_without_losing_rows(isolated_db):
    """A database created before tool_calls existed must still read back."""
    # Build the pre-migration schema by hand.
    with sqlite3.connect(isolated_db) as conn:
        conn.execute(
            """
            CREATE TABLE evaluation_runs (
                run_id TEXT PRIMARY KEY, workflow TEXT NOT NULL,
                created_at TEXT NOT NULL, execution_path TEXT NOT NULL,
                agent_path TEXT, status TEXT NOT NULL, duration_ms INTEGER,
                llm_error TEXT, request_json TEXT, result_json TEXT
            )
            """
        )
        conn.execute(
            "INSERT INTO evaluation_runs VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                "run-legacy",
                "risk-assessment",
                "2026-01-01T00:00:00+00:00",
                "adk",
                '["SourceWise_Orchestrator", "Risk_Agent"]',
                "success",
                1234,
                None,
                "{}",
                "{}",
            ),
        )
        conn.commit()

    legacy = repository.get_run("run-legacy")

    assert legacy is not None
    assert legacy["agent_path"] == ["SourceWise_Orchestrator", "Risk_Agent"]
    # No tool evidence existed for that row: report nothing rather than fail.
    assert legacy["tool_calls"] == []

    # The migration must be idempotent, and the column must now accept writes.
    repository.ensure_schema()
    repository.ensure_schema()
    new_id = repository.save_run(
        workflow="w", meta=_meta(tool_calls=_TOOL_CALLS), request_payload={}, result={}
    )
    assert repository.get_run(new_id)["tool_calls"] == _TOOL_CALLS


def test_persistence_failure_does_not_raise(isolated_db, monkeypatch):
    """A broken database must degrade to 'not persisted', never a 500."""

    def boom():
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(repository, "ensure_schema", boom)

    run_id = repository.save_run(workflow="w", meta=_meta(), request_payload={}, result={})

    assert run_id.startswith("run-")
