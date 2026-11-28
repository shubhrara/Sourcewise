"""
repository.py

Persistence for workflow executions.

Before this module existed, every analysis result was computed, returned to the
browser and then discarded: ``backend/database.py`` only exposed a connection
factory. ``evaluation_runs`` makes runs durable, which is what powers
``GET /api/history``.

Provenance is stored, not just reported: a run's ``execution_path``,
``agent_path`` *and* ``tool_calls`` are all persisted, so a run reviewed later
can show which tool actually ran and with what arguments. Schema changes are
applied as additive ``ALTER TABLE`` migrations so databases created by earlier
versions keep every row they already hold.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from backend.database import get_db_connection

logger = logging.getLogger("sourcewise.repository")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS evaluation_runs (
    run_id          TEXT PRIMARY KEY,
    workflow        TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    execution_path  TEXT NOT NULL,
    agent_path      TEXT,
    tool_calls      TEXT,
    status          TEXT NOT NULL,
    duration_ms     INTEGER,
    llm_error       TEXT,
    request_json    TEXT,
    result_json     TEXT
)
"""

# Columns added after the first release. Each entry is (name, DDL type). They are
# added with ALTER TABLE when missing, so an existing database gains the column
# with every historical row reading back as NULL (rendered as an empty list).
_ADDITIVE_COLUMNS: tuple[tuple[str, str], ...] = (("tool_calls", "TEXT"),)


def _existing_columns(conn: sqlite3.Connection) -> set[str]:
    return {row["name"] for row in conn.execute("PRAGMA table_info(evaluation_runs)")}


def ensure_schema() -> None:
    """Create the persistence table and apply additive migrations."""
    with get_db_connection() as conn:
        conn.execute(_SCHEMA)
        present = _existing_columns(conn)
        for name, ddl_type in _ADDITIVE_COLUMNS:
            if name not in present:
                # SQLite has no IF NOT EXISTS for columns; the PRAGMA check above
                # is what makes this idempotent.
                conn.execute(f"ALTER TABLE evaluation_runs ADD COLUMN {name} {ddl_type}")
                logger.info("Migrated evaluation_runs: added column '%s'", name)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_evaluation_runs_created "
            "ON evaluation_runs (created_at DESC)"
        )
        conn.commit()


def _dumps(value: Any) -> str:
    return json.dumps(value, default=str)


def _loads_list(raw: Optional[str]) -> list[Any]:
    """Decode a JSON list column, tolerating NULL and legacy rows."""
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return parsed if isinstance(parsed, list) else []


def save_run(
    *,
    workflow: str,
    meta: dict[str, Any],
    request_payload: Any,
    result: Any,
    status: str = "success",
) -> str:
    """Persist a completed workflow run and return its run id."""
    run_id = f"run-{uuid.uuid4()}"
    try:
        ensure_schema()
        with get_db_connection() as conn:
            conn.execute(
                """
                INSERT INTO evaluation_runs
                    (run_id, workflow, created_at, execution_path, agent_path,
                     tool_calls, status, duration_ms, llm_error, request_json,
                     result_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    workflow,
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    meta.get("execution_path", "unknown"),
                    _dumps(meta.get("agent_path") or []),
                    _dumps(meta.get("tool_calls") or []),
                    status,
                    meta.get("duration_ms"),
                    meta.get("llm_error"),
                    _dumps(request_payload),
                    _dumps(result),
                ),
            )
            conn.commit()
    except Exception as exc:  # noqa: BLE001 - persistence must never break a response
        logger.warning("Could not persist run for workflow '%s': %s", workflow, exc)
    return run_id


def _row_to_summary(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "run_id": row["run_id"],
        "workflow": row["workflow"],
        "created_at": row["created_at"],
        "execution_path": row["execution_path"],
        "agent_path": _loads_list(row["agent_path"]),
        # Provenance the live response already carried, now durable. Legacy rows
        # predate the column and read back as [].
        "tool_calls": _loads_list(row["tool_calls"]),
        "status": row["status"],
        "duration_ms": row["duration_ms"],
    }


def list_runs(limit: int = 50) -> list[dict[str, Any]]:
    """Return the most recent runs, newest first."""
    ensure_schema()
    with get_db_connection() as conn:
        rows = conn.execute(
            "SELECT run_id, workflow, created_at, execution_path, agent_path, "
            "tool_calls, status, duration_ms FROM evaluation_runs "
            # created_at has second precision, so rowid breaks ties between runs
            # recorded within the same second.
            "ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [_row_to_summary(row) for row in rows]


def get_run(run_id: str) -> Optional[dict[str, Any]]:
    """Return a single run including its full request and result payloads."""
    ensure_schema()
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM evaluation_runs WHERE run_id = ?", (run_id,)
        ).fetchone()
    if row is None:
        return None
    summary = _row_to_summary(row)
    summary["llm_error"] = row["llm_error"]
    summary["request"] = json.loads(row["request_json"] or "null")
    summary["result"] = json.loads(row["result_json"] or "null")
    return summary


def execution_stats() -> dict[str, Any]:
    """Aggregate counts by execution path - used by the health endpoint."""
    ensure_schema()
    with get_db_connection() as conn:
        rows = conn.execute(
            "SELECT execution_path, COUNT(*) AS n FROM evaluation_runs "
            "GROUP BY execution_path"
        ).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM evaluation_runs").fetchone()[0]
    return {
        "total_runs": total,
        "by_execution_path": {row["execution_path"]: row["n"] for row in rows},
    }
