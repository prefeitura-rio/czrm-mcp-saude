"""`czrm_mcp_saude.server`: o que o servidor expõe via MCP e via HTTP."""

import pytest
from fastmcp.exceptions import ToolError

# ---- identidade e inventário ----------------------------------------------


@pytest.mark.asyncio
async def test_servidor_se_identifica_pelo_nome_do_projeto(mcp_client):
    # O smoke da imagem (tests/hurl/smoke.hurl) procura esse nome no initialize.
    assert mcp_client.server_info.name == "czrm-mcp-saude"


@pytest.mark.asyncio
async def test_inventario_do_que_o_servidor_expoe(mcp_client):
    # Falha de propósito quando algo novo é exposto: quem adiciona tool,
    # resource ou prompt atualiza o inventário e escreve os testes do item.
    tools = {tool.name for tool in await mcp_client.list_tools()}
    resources = {str(resource.uri) for resource in await mcp_client.list_resources()}
    templates = {
        template.uri_template for template in await mcp_client.list_resource_templates()
    }
    prompts = {prompt.name for prompt in await mcp_client.list_prompts()}

    assert tools == {"hello"}
    assert resources == set()
    assert templates == set()
    assert prompts == set()


# ---- tool hello ------------------------------------------------------------


@pytest.mark.asyncio
async def test_hello_publica_descricao_e_schema_de_entrada(mcp_client):
    (hello,) = [tool for tool in await mcp_client.list_tools() if tool.name == "hello"]
    schema = hello.input_schema

    assert hello.description == "Devolve uma saudação."
    assert set(schema["properties"]) == {"name"}
    assert schema["properties"]["name"]["type"] == "string"
    assert schema["properties"]["name"]["default"] == "mundo"
    assert "name" not in schema.get("required", [])


@pytest.mark.asyncio
async def test_hello_sem_argumentos_sauda_o_mundo(mcp_client):
    result = await mcp_client.call_tool("hello", {})

    assert result.data == "Olá, mundo!"


@pytest.mark.parametrize(
    "name",
    [
        "Rio",
        "mundo",
        "e2e",
        "nome com espaços",
        "çãéõ 日本語",
        "",
        " ",
        "{name}",
        "%s",
        "linha1\nlinha2",
        "x" * 10_000,
    ],
    ids=[
        "simples",
        "igual-ao-default",
        "alfanumerico",
        "com-espacos",
        "unicode",
        "vazio",
        "so-espaco",
        "chaves-de-format",
        "percent-format",
        "quebra-de-linha",
        "longo",
    ],
)
@pytest.mark.asyncio
async def test_hello_sauda_o_nome_recebido_sem_alterar(mcp_client, name):
    result = await mcp_client.call_tool("hello", {"name": name})

    assert result.is_error is False
    assert result.data == f"Olá, {name}!"


@pytest.mark.asyncio
async def test_hello_devolve_a_saudacao_tambem_como_texto(mcp_client):
    # Clientes que não leem structuredContent (e o smoke) dependem do texto.
    result = await mcp_client.call_tool("hello", {"name": "smoke"})

    assert [block.text for block in result.content] == ["Olá, smoke!"]


@pytest.mark.parametrize(
    "arguments",
    [
        {"name": 123},
        {"name": 1.5},
        {"name": True},
        {"name": None},
        {"name": ["a", "b"]},
        {"name": {"valor": "x"}},
        {"nome": "x"},
        {"name": "x", "extra": 1},
    ],
    ids=[
        "inteiro",
        "float",
        "booleano",
        "nulo",
        "lista",
        "objeto",
        "parametro-com-nome-errado",
        "parametro-a-mais",
    ],
)
@pytest.mark.asyncio
async def test_hello_rejeita_argumentos_invalidos(mcp_client, arguments):
    with pytest.raises(ToolError):
        await mcp_client.call_tool("hello", arguments)


@pytest.mark.asyncio
async def test_hello_invalido_vira_resultado_de_erro_no_protocolo(mcp_client):
    # Sem `raise_on_error`, o cliente recebe o que trafega no MCP: um
    # resultado marcado como erro, e não uma saudação montada com o valor.
    result = await mcp_client.call_tool("hello", {"name": 123}, raise_on_error=False)

    assert result.is_error is True
    assert all("Olá" not in block.text for block in result.content)


# ---- rotas de health -------------------------------------------------------


def test_health_responde_ok_em_texto_puro(http_client):
    response = http_client.get("/health")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert response.text == "OK"


def test_ready_responde_status_ready_em_json(http_client):
    response = http_client.get("/health/ready")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"status": "ready"}


@pytest.mark.parametrize("path", ["/health", "/health/ready"])
@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_rotas_de_health_so_aceitam_leitura(http_client, method, path):
    response = http_client.request(method, path)

    assert response.status_code == 405
