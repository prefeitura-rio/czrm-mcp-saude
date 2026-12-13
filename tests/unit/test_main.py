"""`czrm_mcp_saude.main()`: escolha do transporte e leitura do ambiente."""

from importlib.metadata import entry_points
from unittest.mock import patch

import pytest
from fastmcp import FastMCP

import czrm_mcp_saude

pytestmark = pytest.mark.usefixtures("clean_mcp_env")


def http_kwargs(**overrides):
    """Argumentos esperados no transporte HTTP sem nenhuma variável além de
    `MCP_TRANSPORT=http`."""
    defaults = {
        "transport": "http",
        "host": "0.0.0.0",
        "port": 80,
        "stateless_http": False,
        "show_banner": False,
    }
    return defaults | overrides


# ---- stdio -----------------------------------------------------------------


def test_main_stdio_por_padrao(run_spy):
    czrm_mcp_saude.main()

    run_spy.assert_called_once_with()


def test_main_stdio_explicito_ignora_configuracao_http(monkeypatch, run_spy):
    monkeypatch.setenv("MCP_TRANSPORT", "stdio")
    monkeypatch.setenv("MCP_HOST", "127.0.0.1")
    monkeypatch.setenv("MCP_PORT", "8080")
    monkeypatch.setenv("MCP_STATELESS_HTTP", "true")

    czrm_mcp_saude.main()

    run_spy.assert_called_once_with()


def test_main_stdio_nao_valida_porta(monkeypatch, run_spy):
    # Em stdio a porta nem é lida: um MCP_PORT inválido herdado do shell não
    # pode derrubar o uso local.
    monkeypatch.setenv("MCP_PORT", "nao-e-numero")

    czrm_mcp_saude.main()

    run_spy.assert_called_once_with()


# ---- http ------------------------------------------------------------------


def test_main_http_usa_defaults_do_container(monkeypatch, run_spy):
    monkeypatch.setenv("MCP_TRANSPORT", "http")

    czrm_mcp_saude.main()

    run_spy.assert_called_once_with(**http_kwargs())


def test_main_http_le_configuracao_do_ambiente(monkeypatch, run_spy):
    monkeypatch.setenv("MCP_TRANSPORT", "http")
    monkeypatch.setenv("MCP_HOST", "127.0.0.1")
    monkeypatch.setenv("MCP_PORT", "8080")
    monkeypatch.setenv("MCP_STATELESS_HTTP", "true")

    czrm_mcp_saude.main()

    run_spy.assert_called_once_with(
        transport="http",
        host="127.0.0.1",
        port=8080,
        stateless_http=True,
        show_banner=False,
    )


@pytest.mark.parametrize("transport", ["http", "streamable-http", "sse"])
def test_main_repassa_o_transporte_pedido(monkeypatch, run_spy, transport):
    monkeypatch.setenv("MCP_TRANSPORT", transport)

    czrm_mcp_saude.main()

    run_spy.assert_called_once_with(**http_kwargs(transport=transport))


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("true", True),
        ("TRUE", True),
        ("True", True),
        ("false", False),
        ("FALSE", False),
        ("", False),
        ("0", False),
        ("no", False),
        # Só "true" liga o modo stateless; outros "verdadeiros" comuns não.
        ("1", False),
        ("yes", False),
        (" true ", False),
    ],
)
def test_main_stateless_http_so_liga_com_true(monkeypatch, run_spy, raw, expected):
    monkeypatch.setenv("MCP_TRANSPORT", "http")
    monkeypatch.setenv("MCP_STATELESS_HTTP", raw)

    czrm_mcp_saude.main()

    run_spy.assert_called_once_with(**http_kwargs(stateless_http=expected))


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("1", 1), ("80", 80), ("8080", 8080), ("65535", 65535), (" 8080 ", 8080)],
)
def test_main_converte_a_porta_para_inteiro(monkeypatch, run_spy, raw, expected):
    monkeypatch.setenv("MCP_TRANSPORT", "http")
    monkeypatch.setenv("MCP_PORT", raw)

    czrm_mcp_saude.main()

    run_spy.assert_called_once_with(**http_kwargs(port=expected))


@pytest.mark.parametrize("raw", ["", "abc", "80.5", "8080/tcp"])
def test_main_porta_invalida_falha_antes_de_servir(monkeypatch, run_spy, raw):
    monkeypatch.setenv("MCP_TRANSPORT", "http")
    monkeypatch.setenv("MCP_PORT", raw)

    with pytest.raises(ValueError):
        czrm_mcp_saude.main()

    run_spy.assert_not_called()


# ---- contrato com o FastMCP instalado --------------------------------------
# Os testes acima trocam `mcp.run` inteiro, então não perceberiam um upgrade
# do FastMCP que renomeasse `host`, `port`, `stateless_http` ou `show_banner`.
# Aqui o `run` é o real e só o último passo (o que abriria stdio ou socket) é
# trocado por um mock com a assinatura verdadeira: argumento desconhecido
# vira TypeError.


def test_main_http_entrega_argumentos_aceitos_pelo_fastmcp(monkeypatch, server):
    monkeypatch.setenv("MCP_TRANSPORT", "http")
    monkeypatch.setenv("MCP_HOST", "127.0.0.1")
    monkeypatch.setenv("MCP_PORT", "8080")
    monkeypatch.setenv("MCP_STATELESS_HTTP", "true")

    with (
        patch.object(FastMCP, "run_http_async", autospec=True) as run_http,
        patch.object(FastMCP, "run_stdio_async", autospec=True) as run_stdio,
    ):
        czrm_mcp_saude.main()

    run_http.assert_awaited_once_with(
        server,
        transport="http",
        show_banner=False,
        host="127.0.0.1",
        port=8080,
        stateless_http=True,
    )
    run_stdio.assert_not_awaited()


def test_main_sem_ambiente_sobe_em_stdio_no_fastmcp(server):
    with (
        patch.object(FastMCP, "run_http_async", autospec=True) as run_http,
        patch.object(FastMCP, "run_stdio_async", autospec=True) as run_stdio,
    ):
        czrm_mcp_saude.main()

    run_stdio.assert_awaited_once()
    assert run_stdio.await_args.args[0] is server
    run_http.assert_not_awaited()


@pytest.mark.parametrize("transport", ["", "STDIO", "HTTP", "websocket"])
def test_main_transporte_desconhecido_falha_sem_servir(monkeypatch, transport):
    monkeypatch.setenv("MCP_TRANSPORT", transport)

    with (
        patch.object(FastMCP, "run_http_async", autospec=True) as run_http,
        patch.object(FastMCP, "run_stdio_async", autospec=True) as run_stdio,
        pytest.raises(ValueError, match="Unknown transport"),
    ):
        czrm_mcp_saude.main()

    run_http.assert_not_awaited()
    run_stdio.assert_not_awaited()


# ---- entrypoint ------------------------------------------------------------


def test_console_script_aponta_para_main():
    # O CMD do Dockerfile executa o script `czrm-mcp-saude` do venv.
    (script,) = entry_points(group="console_scripts", name="czrm-mcp-saude")

    assert script.load() is czrm_mcp_saude.main
