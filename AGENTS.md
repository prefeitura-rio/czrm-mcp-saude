# AGENTS.md

Comandos que o CI roda, para rodar localmente antes do PR:

```bash
uv sync --frozen --all-groups
uvx ruff@0.17.7 check . && uvx ruff@0.17.7 format --check .
uv run --frozen pytest --cov --cov-report=term-missing

# smoke da imagem (como no job build do pr-quality-gate)
docker build -t czrm-mcp-saude:local .
docker run -d --name mcp-smoke -p 8080:8080 -e MCP_STATELESS_HTTP=true czrm-mcp-saude:local
hurl --test --variable base_url=http://127.0.0.1:8080 tests/hurl/smoke.hurl
docker rm -f mcp-smoke
```

Regras:

- `uv` sempre com `--frozen`. Dependência nova: `uv add` (pyproject + uv.lock no mesmo commit).
- Python fixado em `.python-version`, no `Dockerfile` e no CI (via `.python-version`).
- Cobertura: o gate reprova abaixo de `COVERAGE_MINIMUM` (pr-quality-gate.yaml) ou se cair mais de
  0,1 pp contra `.github/coverage-baseline.json`. Atualize a baseline quando a cobertura subir.
- PII/LGPD: CPF, nome, endereço, dados de saúde e tokens nunca vão para log, teste, fixture ou PR.
- Deploy: ver a seção Deploy do README.
