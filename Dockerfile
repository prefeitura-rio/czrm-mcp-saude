# ==== build ==================================================================
# Mesma versão do `.python-version` e do CI. Com outra versão na base, o uv
# baixaria um CPython próprio e o venv apontaria para fora de /app.
FROM python:3.14-slim AS build

# Versão do uv fixada. >= 0.13.4 por causa do GHSA-hq85-5cpj-mr62 (CA
# comprometida na loja de certificados embutida).
COPY --from=ghcr.io/astral-sh/uv:0.13.4 /uv /bin/uv

ENV UV_PYTHON_PREFERENCE=only-system \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

# Manifestos primeiro: a camada de dependências só é refeita quando o lock muda.
# `--frozen` falha se o lock estiver fora de sincronia com o pyproject.
COPY pyproject.toml uv.lock .python-version README.md /app/
RUN uv sync --frozen --no-dev --no-install-project

COPY src /app/src
# `--no-editable`: o pacote é instalado dentro do venv, que é o que vai para o
# runtime.
RUN uv sync --frozen --no-dev --no-editable

# ==== runtime ================================================================
FROM python:3.14-slim AS runtime

# Aplica as correções já publicadas para os pacotes da imagem base.
# hadolint ignore=DL3005
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/*

# O runtime não instala nada: sem pip, somem também as CVEs das dependências
# que ele embute (ex.: setuptools, CVE-2025-47273).
RUN rm -rf /usr/local/lib/python3.14/site-packages/pip \
        /usr/local/lib/python3.14/site-packages/pip-*.dist-info \
        /usr/local/bin/pip*

# Usuário sem privilégio, com UID fixo para o `runAsNonRoot` do cluster.
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin app

WORKDIR /app
COPY --from=build /app/.venv /app/.venv

# Falha o build, e não o boot do pod, se o venv não sobreviveu à cópia.
RUN /app/.venv/bin/python -c "import fastmcp, czrm_mcp_saude; print('venv OK')"

# Porta alta: o processo não é root e não pode depender de bind abaixo de 1024.
ENV MCP_TRANSPORT=http \
    MCP_PORT=8080 \
    PYTHONUNBUFFERED=1

EXPOSE 8080

USER 10001

# O binário do venv, sem `uv run`: o runtime não tem uv, e o `uv run` poderia
# recriar o ambiente.
CMD ["/app/.venv/bin/czrm-mcp-saude"]
