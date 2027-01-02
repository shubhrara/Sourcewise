"""Measure the real AI path on a running backend. This uses model quota.

Start the backend with one attempt per request, so a failure is counted once:

    SOURCEWISE_LLM_MAX_ATTEMPTS=1 python -m uvicorn backend.main:app --port 8000

Then, in a second terminal at the repo root:

    python -m evals.run_live

Each run gets one of four outcomes:

    VERIFIED  the AI path served the result
    FALLBACK  the Python engine served it, because the model did not do its job
    BLOCKED   the model quota ran out; the evaluation stops here
    FAILED    the API returned an error

Results are saved in ``evals/results/<date>.json``.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from evals.common import WORKFLOWS, load_cases, mismatches, run_engine

RESULTS_DIR = Path(__file__).resolve().parent / "results"
_QUOTA_WORDS = ("rate limit", "quota", "daily_cap")


def call_api(base: str, path: str, payload: dict[str, Any] | None = None) -> tuple[int, Any]:
    request = urllib.request.Request(
        f"{base}{path}",
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=900) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, {}


def classify(status: int, meta: dict[str, Any]) -> str:
    error = (meta.get("llm_error") or "").lower()
    if status == 429 or any(word in error for word in _QUOTA_WORDS):
        return "BLOCKED"
    if status >= 400:
        return "FAILED"
    return "VERIFIED" if meta.get("execution_path") == "adk" else "FALLBACK"


def record_run(case: dict[str, Any], status: int, body: dict[str, Any]) -> dict[str, Any]:
    """Keep only what the metrics need, so no request data is saved."""
    meta = body.get("_meta") or {}
    expected_keys = set(run_engine(case))
    return {
        "case": case["id"],
        "outcome": classify(status, meta),
        "http_status": status,
        "routed_correctly": WORKFLOWS[case["workflow"]].agent in (meta.get("agent_path") or []),
        "args_match": meta.get("args_match"),
        "has_all_fields": expected_keys <= set(body),
        "expected_answer": status == 200 and not mismatches(body, case["expected"]),
        "ai_summary_status": meta.get("ai_summary_status"),
        "duration_ms": meta.get("duration_ms"),
        "llm_error": meta.get("llm_error"),
    }


def _share(values: list[bool]) -> dict[str, Any]:
    """A rate with its counts, or no rate at all when nothing was measured."""
    hits = sum(values)
    rate = round(hits / len(values), 3) if values else None
    return {"rate": rate, "count": hits, "of": len(values)}


def percentile(values: list[int], percent: int) -> int | None:
    """Nearest-rank percentile: always a value that was really measured."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * percent / 100) - 1)]


def compute_metrics(runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Turn run records into the numbers for EVALS.md.

    Runs stopped by the quota say nothing about the agents, so they are counted
    on their own and left out of every rate.
    """
    done = [run for run in runs if run["outcome"] != "BLOCKED"]
    summaries = [
        run["ai_summary_status"]
        for run in done
        if run["ai_summary_status"] in ("ok", "numbers_mismatch")
    ]
    durations = [run["duration_ms"] for run in done if run["duration_ms"] is not None]
    return {
        "runs": len(done),
        "blocked_by_quota": len(runs) - len(done),
        "routing_accuracy": _share([run["routed_correctly"] for run in done]),
        "tool_call_rate": _share([run["outcome"] == "VERIFIED" for run in done]),
        "fallback_rate": _share([run["outcome"] == "FALLBACK" for run in done]),
        "argument_fidelity": _share(
            [run["args_match"] for run in done if run["args_match"] is not None]
        ),
        "complete_response_rate": _share([run["has_all_fields"] for run in done]),
        "expected_answer_rate": _share([run["expected_answer"] for run in done]),
        "summary_faithfulness": _share([status == "ok" for status in summaries]),
        "latency_p50_ms": percentile(durations, 50),
        "latency_p95_ms": percentile(durations, 95),
    }


def choose_cases(per_workflow: int) -> list[dict[str, Any]]:
    chosen: list[dict[str, Any]] = []
    for workflow in WORKFLOWS:
        chosen += [case for case in load_cases() if case["workflow"] == workflow][:per_workflow]
    return chosen


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure the AI path on a running backend.")
    parser.add_argument("--base", default="http://127.0.0.1:8000/api")
    parser.add_argument("--per-workflow", type=int, default=2, help="cases per workflow (1 to 5)")
    parser.add_argument("--repeat", type=int, default=2, help="how many times to run each case")
    parser.add_argument("--pace", type=float, default=60.0, help="seconds to wait between runs")
    options = parser.parse_args()

    _, health = call_api(options.base, "/health")
    if not health.get("llm_enabled") or not health.get("provider_ready"):
        raise SystemExit("The backend has no working AI path. Turn the AI on and set its key.")

    plan = [case for case in choose_cases(options.per_workflow) for _ in range(options.repeat)]
    runs: list[dict[str, Any]] = []
    for number, case in enumerate(plan, start=1):
        if runs:
            time.sleep(options.pace)
        status, body = call_api(options.base, f"/{case['workflow']}", case["request"])
        run = record_run(case, status, body)
        runs.append(run)
        print(f"[{number}/{len(plan)}] {run['outcome']:<8} {case['id']}", flush=True)
        if run["outcome"] == "BLOCKED":
            print("The model quota ran out, so the evaluation stopped early.")
            break

    now = datetime.now(timezone.utc)
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=False
    ).stdout.strip()
    metrics = compute_metrics(runs)
    RESULTS_DIR.mkdir(exist_ok=True)
    output = RESULTS_DIR / f"{now:%Y-%m-%d-%H%M}.json"
    report = {
        "date": now.isoformat(timespec="seconds"),
        "model": health.get("provider_label"),
        "commit": commit,
        "planned_runs": len(plan),
        "metrics": metrics,
        "runs": runs,
    }
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    print(f"Saved {output}")
    return 0 if metrics["runs"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
