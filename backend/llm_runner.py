"""
llm_runner.py

Single execution path for every ADK-backed backend endpoint.

This module exists because the previous implementation duplicated the same
~60-line Runner loop in all five structured endpoints, and each copy silently
substituted deterministic output when the LLM did not return a tool result.

The contract here is deliberately honest about what happened:

    result, meta = await run_workflow(prompt, tool_prefix="run_")

``meta.execution_path`` is one of:

    "adk"                 the LLM orchestrated and a specialist tool produced
                          the payload that is returned to the caller
    "deterministic"       the LLM path produced no usable tool result, so the
                          deterministic skill engine produced the payload
    "deterministic_error" the LLM path raised (for example a quota error) and
                          the deterministic skill engine produced the payload

Callers surface that value to clients instead of presenting fallback output as
LLM orchestration.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from backend.arg_check import ARGS_CHANGED, ExpectedArgs, args_match
from backend.config import settings

logger = logging.getLogger("sourcewise.llm_runner")

_QUOTA_MARKERS = (
    "429",
    "resource_exhausted",
    "quota",
    "rate limit",
    "rate_limit",
)


@dataclass
class ExecutionMeta:
    """Provenance record for a single workflow execution."""

    execution_path: str
    agent_path: list[str] = field(default_factory=list)
    llm_attempts: int = 0
    llm_error: Optional[str] = None
    duration_ms: int = 0
    # Every function call the orchestrator or a specialist made during the run,
    # in order. This is evidence, not decoration: it is what makes a "no tool
    # result" outcome diagnosable instead of invisible.
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    # Whether the model passed the user's data to the tool unchanged. None means
    # the check did not run, because no accepted tool result came back.
    args_match: Optional[bool] = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "execution_path": self.execution_path,
            "agent_path": self.agent_path,
            "llm_attempts": self.llm_attempts,
            "llm_error": self.llm_error,
            "duration_ms": self.duration_ms,
            "tool_calls": self.tool_calls,
            "args_match": self.args_match,
        }


def is_quota_error(exc: BaseException) -> bool:
    """Return True when an exception looks like an LLM quota/rate-limit failure."""
    text = str(exc).lower()
    return any(marker in text for marker in _QUOTA_MARKERS)


def friendly_llm_error(exc: BaseException) -> str:
    """Convert a raw provider exception into a short, non-leaking message."""
    text = str(exc).lower()
    if "disabled by configuration" in text:
        return (
            "LLM orchestration is disabled (SOURCEWISE_LLM_ENABLED=false), so "
            "free-text chat is unavailable. Structured workflows still work."
        )
    if "exceeded" in text and "timeout" in text:
        return "The orchestration run exceeded its configured time limit."
    if is_quota_error(exc):
        # Provider-neutral: the same message serves Gemini's and Groq's limits.
        return (
            "The model provider rate limit was exceeded. Multi-agent analysis "
            "needs several sequential model calls; retry shortly or raise the quota."
        )
    if any(
        marker in text
        for marker in ("401", "invalid api key", "invalid_api_key", "unauthorized", "authentication")
    ):
        return (
            "The model provider rejected the API key. Check the key for the "
            "provider named by SOURCEWISE_PROVIDER."
        )
    if "not found" in text and "model" in text:
        return (
            "The configured model is not available to this provider. Check "
            "SOURCEWISE_MODEL against the provider's model list."
        )
    return "The language model call failed while orchestrating the request."


def _coerce_tool_response(raw: Any) -> Optional[dict[str, Any]]:
    """Normalise an ADK function response payload into a dict."""
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except (TypeError, ValueError):
            return None
        return parsed if isinstance(parsed, dict) else None
    return None


async def _run_adk_once(
    prompt: str, tool_names: tuple[str, ...]
) -> tuple[Optional[dict], list[str], list[dict[str, Any]]]:
    """Execute one orchestrator pass and capture the specialist tool result.

    Returns ``(tool_result, agent_path, tool_calls)``. ``tool_result`` is
    ``None`` when no matching tool response was produced during the run;
    ``tool_calls`` records every function call that was actually made, which is
    what distinguishes "the agent called the wrong tool" from "the agent called
    no tool at all".
    """
    # Imported lazily so that unit tests can import this module without booting
    # the full ADK dependency graph.
    from google.adk import Runner
    from google.genai import types

    from agents.orchestrator_agent import orchestrator_agent
    from backend.services import session_service
    from backend.services import artifact_service

    session_id = f"run-{time.time_ns()}"
    await session_service.create_session(
        app_name=settings.app_name,
        user_id="api-user",
        session_id=session_id,
    )

    runner = Runner(
        app_name=settings.app_name,
        agent=orchestrator_agent,
        session_service=session_service,
        artifact_service=artifact_service,
    )

    user_message = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])

    tool_result: Optional[dict[str, Any]] = None
    agent_path: list[str] = []
    tool_calls: list[dict[str, Any]] = []
    started = time.monotonic()

    async for event in runner.run_async(
        user_id="api-user",
        session_id=session_id,
        new_message=user_message,
    ):
        author = getattr(event, "author", None)
        if author and author not in agent_path:
            agent_path.append(author)

        for call in event.get_function_calls() or []:
            tool_calls.append(
                {
                    "agent": author,
                    "tool": getattr(call, "name", "") or "",
                    "args": getattr(call, "args", None) or {},
                }
            )

        for response in event.get_function_responses() or []:
            name = getattr(response, "name", "") or ""
            if name not in tool_names:
                continue
            candidate = _coerce_tool_response(getattr(response, "response", None))
            if candidate is not None:
                logger.info("Captured ADK tool response: %s", name)
                tool_result = candidate

        error_code = getattr(event, "error_code", None)
        if error_code:
            raise RuntimeError(getattr(event, "error_message", "") or str(error_code))

        if time.monotonic() - started > settings.llm_timeout_seconds:
            raise TimeoutError(
                f"ADK run exceeded {settings.llm_timeout_seconds:.0f}s timeout"
            )

    return tool_result, agent_path, tool_calls


async def run_workflow(
    prompt: str,
    *,
    tool_names: tuple[str, ...],
    fallback: Callable[[], dict[str, Any]],
    workflow: str = "unknown",
    expected_args: Optional[ExpectedArgs] = None,
) -> tuple[dict[str, Any], ExecutionMeta]:
    """Run an ADK workflow, falling back to deterministic skills if needed.

    Args:
        prompt: The natural-language instruction handed to the orchestrator.
        tool_names: Exact specialist tool names whose responses are accepted.
            Matching is exact so that an early helper call (for example
            ``run_supplier_profile``) cannot be mistaken for the workflow's
            intended tool (``run_supplier_comparison``).
        fallback: Zero-argument callable producing the deterministic result.
        workflow: Workflow label used for logging and persistence.
        expected_args: The data the user submitted. When given, a tool result is
            accepted only if the model passed exactly this data to the tool.

    Returns:
        ``(result, meta)``. ``meta.execution_path`` records which path served
        the response.
    """
    started = time.monotonic()
    meta = ExecutionMeta(execution_path="deterministic", agent_path=[], llm_attempts=0)

    if not settings.llm_enabled:
        meta.llm_error = "LLM orchestration is disabled by configuration."
        result = fallback()
        meta.duration_ms = int((time.monotonic() - started) * 1000)
        logger.info("[%s] served by deterministic engine (LLM disabled)", workflow)
        return result, meta

    for attempt in range(1, settings.llm_max_attempts + 1):
        meta.llm_attempts = attempt
        try:
            result, agent_path, tool_calls = await _run_adk_once(prompt, tool_names)
            meta.agent_path = agent_path
            meta.tool_calls = tool_calls
            if result is not None and expected_args is not None:
                meta.args_match = args_match(tool_calls, tool_names, expected_args)
                if not meta.args_match:
                    # The result was computed from data the user did not submit,
                    # so it is discarded. The tool calls stay in the record.
                    meta.llm_error = ARGS_CHANGED
                    logger.warning(
                        "[%s] model changed the tool arguments; using deterministic engine.",
                        workflow,
                    )
                    break
            if result is not None:
                meta.execution_path = "adk"
                meta.duration_ms = int((time.monotonic() - started) * 1000)
                logger.info(
                    "[%s] served via ADK orchestration (agents=%s, %.0fms)",
                    workflow,
                    " -> ".join(agent_path) or "n/a",
                    meta.duration_ms,
                )
                return result, meta

            # The LLM completed but never produced a response from an accepted
            # tool. Report which tools it did call, so a wrong-tool selection
            # is visibly different from no tool call at all.
            called = [c["tool"] for c in tool_calls if c["tool"] != "transfer_to_agent"]
            meta.execution_path = "deterministic"
            meta.llm_error = (
                "The orchestrator finished without invoking "
                f"{', '.join(tool_names)}."
                + (f" Tools it did call: {', '.join(called)}." if called else "")
            )
            logger.warning(
                "[%s] ADK produced no matching tool result (agents=%s, calls=%s); "
                "using deterministic engine.",
                workflow,
                " -> ".join(agent_path) or "n/a",
                ", ".join(called) or "none",
            )
            break

        except Exception as exc:  # noqa: BLE001 - provider errors are untyped
            meta.llm_error = friendly_llm_error(exc)
            meta.execution_path = "deterministic_error"
            logger.warning(
                "[%s] ADK attempt %d/%d failed: %s",
                workflow,
                attempt,
                settings.llm_max_attempts,
                exc,
            )
            if attempt < settings.llm_max_attempts:
                await asyncio.sleep(settings.llm_backoff_seconds * attempt)
                continue
            break

    result = fallback()
    meta.duration_ms = int((time.monotonic() - started) * 1000)
    logger.info(
        "[%s] served by deterministic engine (%s, %.0fms)",
        workflow,
        meta.execution_path,
        meta.duration_ms,
    )
    return result, meta


async def run_conversation(prompt: str) -> tuple[str, ExecutionMeta]:
    """Run a free-text conversation through the orchestrator.

    Unlike :func:`run_workflow`, there is no deterministic equivalent for a
    natural-language answer, so failures are raised to the caller rather than
    replaced with fabricated content. The API layer converts them into a 503.

    Returns:
        ``(response_text, meta)``.
    """
    from google.adk import Runner
    from google.genai import types

    from agents.orchestrator_agent import orchestrator_agent
    from backend.services import artifact_service, session_service

    started = time.monotonic()
    meta = ExecutionMeta(execution_path="adk", llm_attempts=0)

    if not settings.llm_enabled:
        raise RuntimeError(
            "LLM orchestration is disabled by configuration; free-text chat "
            "requires a model. Use a structured workflow instead."
        )

    for attempt in range(1, settings.llm_max_attempts + 1):
        meta.llm_attempts = attempt
        try:
            session_id = f"chat-{time.time_ns()}"
            await session_service.create_session(
                app_name=settings.app_name,
                user_id="api-user",
                session_id=session_id,
            )
            runner = Runner(
                app_name=settings.app_name,
                agent=orchestrator_agent,
                session_service=session_service,
                artifact_service=artifact_service,
            )
            message = types.Content(
                role="user", parts=[types.Part.from_text(text=prompt)]
            )

            final_text = ""
            agent_path: list[str] = []
            async for event in runner.run_async(
                user_id="api-user",
                session_id=session_id,
                new_message=message,
            ):
                author = getattr(event, "author", None)
                if author and author not in agent_path:
                    agent_path.append(author)

                content = getattr(event, "content", None)
                if content and content.parts:
                    for part in content.parts:
                        text = getattr(part, "text", None)
                        if text:
                            final_text = text

                error_code = getattr(event, "error_code", None)
                if error_code:
                    raise RuntimeError(
                        getattr(event, "error_message", "") or str(error_code)
                    )

                if time.monotonic() - started > settings.llm_timeout_seconds:
                    raise TimeoutError(
                        f"ADK run exceeded {settings.llm_timeout_seconds:.0f}s timeout"
                    )

            if not final_text:
                raise RuntimeError("The orchestrator produced no text response.")

            meta.agent_path = agent_path
            meta.duration_ms = int((time.monotonic() - started) * 1000)
            logger.info(
                "[chat] answered by %s in %.0fms",
                " -> ".join(agent_path) or "n/a",
                meta.duration_ms,
            )
            return final_text, meta

        except Exception as exc:  # noqa: BLE001 - provider errors are untyped
            meta.llm_error = friendly_llm_error(exc)
            logger.warning("[chat] attempt %d/%d failed: %s", attempt, settings.llm_max_attempts, exc)
            if attempt < settings.llm_max_attempts:
                await asyncio.sleep(settings.llm_backoff_seconds * attempt)
                continue
            meta.duration_ms = int((time.monotonic() - started) * 1000)
            raise
