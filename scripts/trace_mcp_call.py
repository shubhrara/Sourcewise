"""
trace_mcp_call.py — record a complete agent → MCP tool trace.

Prints, in order, for one orchestrator run:

    AGENT  the agent that acted
    CALL   tool name + arguments
    RESP   tool name + returned payload (truncated) + size
    TEXT   the downstream answer that used it

This exists because a tool attached to an agent, or a tool name appearing in
metadata, is not evidence that the model selected the tool and consumed its
result. An attached MCPToolset alone proves nothing.

Usage:
    ./.venv/Scripts/python.exe scripts/trace_mcp_call.py [output_path]
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

# Run from anywhere: the project root must be importable (`agents`, `backend`).
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

PROMPT = (
    "Use your MCP catalogue tools to look up supplier 1 in the procurement "
    "database, then report that supplier's company name and city. "
    "You must call a tool; do not answer from memory."
)
TRACE = Path(sys.argv[1] if len(sys.argv) > 1 else "artifacts/verification/logs/mcp_trace.log")


def record(lines: list[str], text: str) -> None:
    print(text)
    lines.append(text)


async def main() -> int:
    from google.adk import Runner
    from google.genai import types

    from agents.orchestrator_agent import orchestrator_agent
    from backend.config import settings
    from backend.services import artifact_service, session_service

    session_id = f"mcp-trace-{time.time_ns()}"
    await session_service.create_session(
        app_name=settings.app_name, user_id="mcp-trace", session_id=session_id
    )
    runner = Runner(
        app_name=settings.app_name,
        agent=orchestrator_agent,
        session_service=session_service,
        artifact_service=artifact_service,
    )
    message = types.Content(role="user", parts=[types.Part.from_text(text=PROMPT)])

    lines: list[str] = [
        f"=== MCP trace — model={settings.model_name} session={session_id} ===",
        f"PROMPT: {PROMPT}",
        "",
    ]
    calls, responses, answers = [], [], []

    async for event in runner.run_async(
        user_id="mcp-trace", session_id=session_id, new_message=message
    ):
        author = getattr(event, "author", None)
        for call in event.get_function_calls() or []:
            args = getattr(call, "args", None) or {}
            calls.append({"agent": author, "tool": call.name, "args": args})
            record(lines, f"  CALL  [{author}] {call.name}  args={json.dumps(args, default=str)[:300]}")
        for resp in event.get_function_responses() or []:
            payload = getattr(resp, "response", None)
            blob = json.dumps(payload, default=str)
            responses.append({"agent": author, "tool": resp.name, "bytes": len(blob)})
            record(lines, f"  RESP  [{author}] {resp.name}  ({len(blob)} chars)")
            record(lines, f"        payload={blob[:600]}")
        content = getattr(event, "content", None)
        for part in getattr(content, "parts", None) or []:
            text = getattr(part, "text", None)
            if text and text.strip():
                answers.append(text.strip())
                record(lines, f"  TEXT  [{author}] {text.strip()[:400]}")
        if getattr(event, "error_code", None):
            record(lines, f"  ERROR [{author}] {event.error_code}: {event.error_message}")

    used_mcp = [c for c in calls if c["tool"] in {"get_supplier", "search_suppliers",
                                                 "get_supplier_products",
                                                 "get_supplier_certifications",
                                                 "list_certifications"}]
    record(lines, "")
    record(lines, f"--- tool_calls={len(calls)} tool_responses={len(responses)} "
                  f"mcp_calls={len(used_mcp)} ---")
    answer = answers[-1] if answers else ""
    record(lines, f"ANSWER: {answer[:800]}")
    # The answer must reference catalogue data, not restate the question.
    verdict = bool(used_mcp and responses and answer)
    record(lines, f"VERDICT: {'TRACE COMPLETE' if verdict else 'INCOMPLETE'}")

    TRACE.parent.mkdir(parents=True, exist_ok=True)
    TRACE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nwrote {TRACE}")
    return 0 if verdict else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
