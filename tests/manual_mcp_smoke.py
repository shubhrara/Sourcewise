import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def test_tool(session, tool_name, arguments):
    """Generic helper to test a single MCP tool."""
    print("=" * 70)
    print(f"TESTING: {tool_name}")
    print(f"Arguments: {arguments}")

    try:
        result = await session.call_tool(tool_name, arguments)

        print("\n✅ SUCCESS")
        print("Response:\n")

        if hasattr(result, "content"):
            for item in result.content:
                if hasattr(item, "text"):
                    print(item.text)
                else:
                    print(item)
        else:
            print(result)

        return True

    except Exception as e:
        print("\n❌ FAILED")
        print(type(e).__name__)
        print(e)
        return False


async def main():

    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.server"],
    )

    print("=" * 70)
    print("STARTING MCP INTEGRATION TEST")
    print("=" * 70)

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:

            print("\nConnecting...")
            await session.initialize()

            print("✅ Connected Successfully\n")

            print("=" * 70)
            print("REGISTERED TOOLS")
            print("=" * 70)

            tools = await session.list_tools()

            for tool in tools.tools:
                print(f"• {tool.name}")

            print()

            results = {}

            results["search_suppliers"] = await test_tool(
                session,
                "search_suppliers",
                {"city": "Pune"},
            )

            results["get_supplier"] = await test_tool(
                session,
                "get_supplier",
                {"supplier_id": 1},
            )

            results["get_supplier_products"] = await test_tool(
                session,
                "get_supplier_products",
                {"supplier_id": 1},
            )

            results["get_supplier_certifications"] = await test_tool(
                session,
                "get_supplier_certifications",
                {"supplier_id": 1},
            )

            results["get_supplier_profile"] = await test_tool(
                session,
                "get_supplier_profile",
                {"supplier_id": 1},
            )

            results["load_rfq_template"] = await test_tool(
                session,
                "load_rfq_template",
                {"template_name": "standard_rfq"},
            )

            print("\n")
            print("=" * 70)
            print("FINAL SUMMARY")
            print("=" * 70)

            passed = 0

            for name, status in results.items():
                if status:
                    print(f"✅ {name}")
                    passed += 1
                else:
                    print(f"❌ {name}")

            print("\n")
            print(f"Passed: {passed}/{len(results)}")

            if passed == len(results):
                print("\n🎉 ALL MCP TOOLS ARE WORKING CORRECTLY!")
            else:
                print("\n⚠️ Some tools need attention.")


if __name__ == "__main__":
    asyncio.run(main())