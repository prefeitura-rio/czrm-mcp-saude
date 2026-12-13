"""E2E contra o preview do blue-green em staging, antes da promoção.

Roda no deploy-staging com port-forward para o Service de preview:

    export PREVIEW_BASE_URL=http://127.0.0.1:8080
    uv run --frozen python tests/e2e/run_preview_e2e.py

Sai com 0 se tudo passou; com 1 no primeiro caso que falhar, e o workflow
aborta o rollout.
"""

import asyncio
import os
import sys
import urllib.request

from fastmcp import Client

BASE_URL = os.environ.get("PREVIEW_BASE_URL", "http://127.0.0.1:8080").rstrip("/")
TIMEOUT_S = float(os.environ.get("PREVIEW_E2E_TIMEOUT", "30"))


def check_http(path: str) -> None:
    with urllib.request.urlopen(f"{BASE_URL}{path}", timeout=TIMEOUT_S) as resp:
        if resp.status != 200:
            raise AssertionError(f"GET {path}: HTTP {resp.status}")


async def check_mcp() -> None:
    async with Client(f"{BASE_URL}/mcp", timeout=TIMEOUT_S) as client:
        tools = {tool.name for tool in await client.list_tools()}
        if "hello" not in tools:
            raise AssertionError(f"tool hello ausente; tools: {sorted(tools)}")
        result = await client.call_tool("hello", {"name": "e2e"})
        if result.data != "Olá, e2e!":
            raise AssertionError(f"hello devolveu {result.data!r}")


def main() -> int:
    cases = [
        ("GET /health", lambda: check_http("/health")),
        ("GET /health/ready", lambda: check_http("/health/ready")),
        ("MCP list_tools + call_tool hello", lambda: asyncio.run(check_mcp())),
    ]
    for name, case in cases:
        try:
            case()
        except Exception as exc:
            print(f"FAIL {name}: {exc}")
            return 1
        print(f"PASS {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
