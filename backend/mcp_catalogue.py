"""Deterministic MCP catalogue lookup.

The agent path is preferred: it shows that the orchestrator selected the
catalogue tool. Production showed that the orchestrator sometimes lists the
tools and then answers without calling one, which used to turn every such
question into a 503.

This module provides a narrow, deterministic fallback. It maps a question to
one of the real read-only MCP tools, starts ``mcp_server.server`` over stdio,
calls that tool, and returns the tool's own payload. It never synthesises a
supplier record: an unrecognised question, a tool error or a timeout raises
``CatalogueLookupError`` and the endpoint reports the failure.

Every call also lists the tools the MCP session exposed, which makes the
response evidence of a live MCP session rather than an assumption.
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

_PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Read-only catalogue tools exposed by mcp_server.tools. The agent toolset uses
# the same filter; keeping one list avoids the two surfaces drifting apart.
CATALOGUE_TOOLS: tuple[str, ...] = (
    "get_supplier",
    "search_suppliers",
    "search_suppliers_for_procurement",
    "get_supplier_products",
    "get_supplier_certifications",
    "get_supplier_procurement_inputs",
)

DEFAULT_TIMEOUT_SECONDS = 20.0


class CatalogueLookupError(RuntimeError):
    """The catalogue could not be read without inventing an answer."""


@dataclass
class DeterministicLookup:
    """One deterministic MCP tool call and its result provenance."""

    tool: str
    arguments: dict[str, Any]
    result: Any
    elapsed_ms: int
    session_tools: list[str] = field(default_factory=list)

    def provenance(self) -> dict[str, Any]:
        return {
            "tool": self.tool,
            "arguments": self.arguments,
            "elapsed_ms": self.elapsed_ms,
            "session_tools": self.session_tools,
        }


def _supplier_id(question: str) -> int | None:
    """Extract a catalogue supplier id from common phrasings."""
    patterns = (
        r"\bSUP[-\s]?0*(\d+)\b",
        r"\bsupplier\s*(?:id|number|#)?\s*0*(\d+)\b",
        r"\bid\s*0*(\d+)\b",
    )
    for pattern in patterns:
        match = re.search(pattern, question, re.IGNORECASE)
        if match:
            return int(match.group(1))
    return None


def _city(question: str) -> str | None:
    match = re.search(
        r"\bin\s+([A-Za-z][A-Za-z'-]*)(?:\s+([A-Z][A-Za-z'-]*))?", question
    )
    if not match:
        return None
    parts = [part for part in match.groups() if part]
    return " ".join(parts) if parts else None


def plan_lookup(question: str) -> tuple[str, dict[str, Any]]:
    """Map a question onto one real MCP tool and its arguments.

    Only forms that map unambiguously are accepted. Anything else raises, so
    the caller can report that the question needs a supplier id or location
    instead of guessing at a filter and presenting an empty search as an answer.
    """
    text = question.strip()

    supplier_id = _supplier_id(text)
    if supplier_id is not None:
        if re.search(r"\bproducts?\b", text, re.IGNORECASE):
            return "get_supplier_products", {"supplier_id": supplier_id}
        if re.search(r"\bcertif\w*|\bISO\b|\btrust\b", text, re.IGNORECASE):
            return "get_supplier_certifications", {"supplier_id": supplier_id}
        if re.search(r"\bprocurement\s+inputs?\b", text, re.IGNORECASE):
            return "get_supplier_procurement_inputs", {"supplier_id": supplier_id}
        return "get_supplier", {"supplier_id": supplier_id}

    city = _city(text)
    if city:
        return "search_suppliers", {"city": city}

    named = re.search(
        r"\b(?:named|called)\s+([A-Za-z][A-Za-z0-9&.' -]{1,40})", text, re.IGNORECASE
    )
    if named:
        return "search_suppliers", {"name_query": named.group(1).strip(" ?.,")}

    raise CatalogueLookupError(
        "The question could not be mapped to a catalogue filter deterministically. "
        "Ask with a supplier id (for example 'Who is supplier 1?') or a city "
        "(for example 'Which suppliers are in Mumbai?')."
    )


def _decode_tool_result(result: Any) -> Any:
    """Return the tool's own payload from an MCP CallToolResult."""
    if getattr(result, "isError", False):
        texts = [
            getattr(item, "text", "")
            for item in (getattr(result, "content", None) or [])
        ]
        raise CatalogueLookupError(
            "The MCP catalogue tool returned an error: "
            + (" ".join(t for t in texts if t).strip() or "no detail supplied")
        )

    structured = getattr(result, "structuredContent", None)
    if isinstance(structured, dict):
        # FastMCP wraps a tool's return value under "result".
        if set(structured) == {"result"}:
            return structured["result"]
        return structured

    texts = [
        getattr(item, "text", "")
        for item in (getattr(result, "content", None) or [])
        if getattr(item, "text", None)
    ]
    if len(texts) == 1:
        try:
            return json.loads(texts[0])
        except json.JSONDecodeError:
            return texts[0]
    if texts:
        return texts
    return None


async def _call_tool(
    tool: str, arguments: dict[str, Any], timeout: float
) -> tuple[Any, list[str]]:
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.server"],
        cwd=str(_PROJECT_ROOT),
    )

    async def _session() -> tuple[Any, list[str]]:
        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listed = await session.list_tools()
                tool_names = [item.name for item in listed.tools]
                if tool not in tool_names:
                    raise CatalogueLookupError(
                        f"The MCP session did not expose '{tool}'. "
                        f"Available tools: {', '.join(tool_names) or 'none'}."
                    )
                result = await session.call_tool(tool, arguments)
                return _decode_tool_result(result), tool_names

    try:
        return await asyncio.wait_for(_session(), timeout=timeout)
    except asyncio.TimeoutError as exc:
        raise CatalogueLookupError(
            f"The MCP catalogue session did not answer within {timeout:.0f}s."
        ) from exc
    except CatalogueLookupError:
        raise
    except Exception as exc:  # noqa: BLE001 - transport errors are untyped
        raise CatalogueLookupError(
            f"The MCP catalogue session failed: {type(exc).__name__}: {exc}"
        ) from exc


async def lookup_from_catalogue(
    question: str, timeout: float = DEFAULT_TIMEOUT_SECONDS
) -> DeterministicLookup:
    """Execute one real MCP catalogue tool for a deterministically mapped question."""
    tool, arguments = plan_lookup(question)
    started = time.monotonic()
    result, tool_names = await _call_tool(tool, arguments, timeout)
    return DeterministicLookup(
        tool=tool,
        arguments=arguments,
        result=result,
        elapsed_ms=int((time.monotonic() - started) * 1000),
        session_tools=tool_names,
    )
