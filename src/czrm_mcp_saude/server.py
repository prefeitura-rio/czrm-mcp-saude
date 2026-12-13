from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse

mcp = FastMCP("czrm-mcp-saude")


@mcp.tool
def hello(name: str = "mundo") -> str:
    """Devolve uma saudação."""
    return f"Olá, {name}!"


# Liveness: trivial de propósito, nunca consulta dependência. Se consultasse,
# uma dependência fora do ar faria o kubelet reiniciar o pod.
@mcp.custom_route("/health", methods=["GET"])
async def health(_: Request) -> PlainTextResponse:
    return PlainTextResponse("OK")


# Readiness: é aqui que entram as checagens de dependência (BigQuery etc.)
# quando existirem. Falhar aqui tira o pod do Service sem reiniciá-lo.
@mcp.custom_route("/health/ready", methods=["GET"])
async def ready(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ready"})
