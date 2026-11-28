"""End-to-end MCP transport test.

Spawns the real MCP server over stdio - the same transport the Supplier Agent's
``MCPToolset`` is configured with - and calls every registered tool. This is the
test that proves MCP is genuinely wired up rather than merely importable.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

PROJECT_ROOT = Path(__file__).resolve().parent.parent

EXPECTED_TOOLS = {
    "search_suppliers",
    "get_supplier",
    "get_supplier_products",
    "get_supplier_certifications",
    "get_supplier_profile",
    "load_rfq_template",
    "get_supplier_procurement_inputs",
    "search_suppliers_for_procurement",
}


def _text(result) -> str:
    parts = []
    for item in getattr(result, "content", []) or []:
        text = getattr(item, "text", None)
        if text:
            parts.append(text)
    return "\n".join(parts)


def test_mcp_server_over_stdio():
    """Every MCP tool responds over a real stdio session."""

    async def run() -> dict[str, str]:
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "mcp_server.server"],
            cwd=str(PROJECT_ROOT),
        )
        outputs: dict[str, str] = {}
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                listed = await session.list_tools()
                names = {tool.name for tool in listed.tools}
                outputs["__tools__"] = ",".join(sorted(names))

                calls = {
                    "search_suppliers": {"city": "Mumbai"},
                    "get_supplier": {"supplier_id": 1},
                    "get_supplier_products": {"supplier_id": 1},
                    "get_supplier_certifications": {"supplier_id": 1},
                    "get_supplier_profile": {"supplier_id": 1},
                    "load_rfq_template": {"template_name": "standard_rfq"},
                    "get_supplier_procurement_inputs": {"supplier_id": 1},
                    "search_suppliers_for_procurement": {"limit": 2},
                }
                for name, arguments in calls.items():
                    result = await session.call_tool(name, arguments)
                    outputs[name] = _text(result)
        return outputs

    outputs = asyncio.run(run())

    advertised = set(outputs.pop("__tools__").split(","))
    assert advertised == EXPECTED_TOOLS

    assert "Mumbai" in outputs["search_suppliers"]
    assert "Apex Merchandising" in outputs["get_supplier"]
    assert "product" in outputs["get_supplier_products"].lower()
    assert "trust_score" in outputs["get_supplier_certifications"]
    assert outputs["get_supplier_profile"].startswith("# ")
    assert "RFQ" in outputs["load_rfq_template"]
    assert "supplier_name" in outputs["get_supplier_procurement_inputs"]
    assert "supplier_name" in outputs["search_suppliers_for_procurement"]


def test_mcp_tools_are_attached_to_the_supplier_agent():
    """The Supplier Agent must expose the MCP toolset, not just the Python tools."""
    pytest.importorskip("google.adk")
    from agents.supplier_agent import supplier_agent

    toolsets = [t for t in supplier_agent.tools if type(t).__name__ == "MCPToolset"]
    assert len(toolsets) == 1, "Supplier Agent has no MCP toolset attached"

    async def list_tools():
        toolset = toolsets[0]
        try:
            return await toolset.get_tools()
        finally:
            await toolset.close()

    tools = asyncio.run(list_tools())
    names = {tool.name for tool in tools}

    # Only the read-only catalogue tools are exposed to the model.
    assert names == {
        "search_suppliers",
        "search_suppliers_for_procurement",
        "get_supplier",
        "get_supplier_products",
        "get_supplier_certifications",
        "get_supplier_procurement_inputs",
    }
