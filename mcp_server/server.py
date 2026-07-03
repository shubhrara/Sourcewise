from mcp.server.fastmcp import FastMCP

# 1. Create the FastMCP instance first
mcp = FastMCP(
    name="SourceWise MCP"
)

# 2. Import tools immediately afterwards to execute and register all @mcp.tool() decorators.
# Because the mcp instance is already created above, this completely avoids circular imports.
import mcp_server.tools

if __name__ == "__main__":
    import sys
    # Due to Python's dual-import behavior when executing a module as __main__, 
    # tools.py imports 'mcp_server.server', creating a canonical module instance of mcp.
    # We must grab that exact canonical instance (which has the tools registered) and run it.
    if "mcp_server.server" in sys.modules:
        mcp = sys.modules["mcp_server.server"].mcp

    mcp.run()
