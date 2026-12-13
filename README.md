# czrm-mcp-saude

Servidor [MCP](https://modelcontextprotocol.io) de saúde, feito com [FastMCP](https://gofastmcp.com) 4.x.
Por enquanto é um *hello world*: expõe uma única tool, `hello`.

## Requisitos

- [uv](https://docs.astral.sh/uv/) (ele instala o Python 3.14 se precisar)

## Instalação

```bash
uv sync
```

## Uso

```bash
# stdio (padrão dos clientes MCP, como Claude Desktop e Claude Code)
uv run czrm-mcp-saude

# HTTP em http://localhost:8000/mcp
uv run fastmcp run src/czrm_mcp_saude/server.py -t http -p 8000

# listar e chamar as tools sem cliente
uv run fastmcp list src/czrm_mcp_saude/server.py
uv run fastmcp call src/czrm_mcp_saude/server.py hello name=Rio

# testes
uv run pytest

# o mesmo que o CI (lint, cobertura, smoke da imagem): ver AGENTS.md
```

## Estrutura

```text
src/czrm_mcp_saude/
├── __init__.py   # entrypoint `czrm-mcp-saude`: stdio, ou HTTP com MCP_TRANSPORT=http
└── server.py     # instância FastMCP, tools e /health, /health/ready
tests/                # pytest; hurl/ (smoke da imagem) e e2e/ (preview em staging)
k8s/{staging,prod}/   # Argo Rollouts: blue-green em staging, canary em produção
.github/workflows/    # quality gate, SAST, deploy de staging, release
scripts/ci/           # scripts chamados pelos workflows
```

Para adicionar uma tool, crie uma função com `@mcp.tool` em `server.py`: a docstring vira a
descrição e os type hints viram o schema dos argumentos.

## Deploy

| Evento | Workflow | O que acontece |
|---|---|---|
| PR para a `main` | `pr-quality-gate.yaml`, `sast.yml` | lint, Trivy, testes com gate de cobertura, smoke Hurl na imagem, Sonar |
| Merge na `main` | `deploy-staging.yaml` | imagem no GHCR → digest em `k8s/staging` → blue-green → E2E no preview → promote |
| Release `vAAAA.MM.DD-N` | `release.yaml` | imagem no GHCR → digest em `k8s/prod` → canary 25/50/100 com análise |

O Argo CD sincroniza `k8s/<ambiente>` da `main`. A autenticação no GCP é por Workload Identity
Federation, com as variáveis `GCP_PROJECT_ID_*`, `GCP_WIF_PROVIDER_*` e `GCP_SERVICE_ACCOUNT_*`
(`_STAGING` e `_PROD`) do repositório.
