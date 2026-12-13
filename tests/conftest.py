"""Fixtures compartilhadas pela suíte.

Nada aqui abre socket nem sobe processo: o cliente MCP fala com o servidor em
memória e o cliente HTTP chama a aplicação ASGI diretamente.
"""

from collections.abc import AsyncIterator, Iterator
from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from fastmcp import Client, FastMCP
from starlette.testclient import TestClient

import czrm_mcp_saude
from czrm_mcp_saude.server import mcp

# Toda variável de ambiente lida por `czrm_mcp_saude.main()`.
MCP_ENV_VARS = ("MCP_TRANSPORT", "MCP_HOST", "MCP_PORT", "MCP_STATELESS_HTTP")


@pytest.fixture
def server() -> FastMCP:
    """A instância do servidor MCP exportada pelo pacote."""
    return mcp


@pytest_asyncio.fixture
async def mcp_client(server: FastMCP) -> AsyncIterator[Client]:
    """Cliente MCP conectado ao servidor em memória (sem rede)."""
    async with Client(server) as client:
        yield client


@pytest.fixture
def http_client(server: FastMCP) -> Iterator[TestClient]:
    """Cliente HTTP sobre a aplicação ASGI do servidor (sem socket)."""
    with TestClient(server.http_app()) as client:
        yield client


@pytest.fixture
def clean_mcp_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Remove as variáveis `MCP_*` do ambiente de quem roda os testes.

    Devolve o `monkeypatch` para o teste definir só o que interessa ao caso.
    """
    for var in MCP_ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    return monkeypatch


@pytest.fixture
def run_spy(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Substitui `mcp.run` por um espião: `main()` não chega a servir nada."""
    spy = MagicMock(name="mcp.run")
    monkeypatch.setattr(czrm_mcp_saude.mcp, "run", spy)
    return spy
