import os

from czrm_mcp_saude.server import mcp


def main() -> None:
    """Local: stdio. Container: `MCP_TRANSPORT=http` (streamable HTTP em /mcp)."""
    transport = os.getenv("MCP_TRANSPORT", "stdio")
    if transport == "stdio":
        mcp.run()
        return
    mcp.run(
        transport=transport,
        host=os.getenv("MCP_HOST", "0.0.0.0"),
        port=int(os.getenv("MCP_PORT", "80")),
        stateless_http=os.getenv("MCP_STATELESS_HTTP", "false").lower() == "true",
        show_banner=False,
    )
